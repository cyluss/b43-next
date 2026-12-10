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
printf '02:11:22:33:44:55\n' > "$pdir/macaddr"
eq "params mac masked" "$(diag_module_params "$pdir")" "amsdu=3
hw_crypto=Y
macaddr=xx:xx:xx:xx:xx:xx"

# #31 DAILY_SET
eq "set parse empty"   "$(diag_daily_set_parse '')" ""
eq "set parse two"     "$(diag_daily_set_parse 'txrate_vht=0,txhdr_ac_bw=1')" "txrate_vht 0
txhdr_ac_bw 1"
r=0; out="$(diag_daily_set_parse 'txrate_vht')" || r=$?
eq "set parse no ="    "$r" 1
r=0; out="$(diag_daily_set_parse '=3')" || r=$?
eq "set parse no name" "$r" 1
r=0; out="$(diag_daily_set_parse 'a/b=3')" || r=$?
eq "set parse bad name" "$r" 1
eq "set conf empty"    "$(diag_daily_set_conf '' mod)" ""
eq "set conf two"      "$(diag_daily_set_conf 'txrate_vht=0,txhdr_ac_bw=1' bcm43602_min_drv)" \
  "options bcm43602_min_drv txrate_vht=0 txhdr_ac_bw=1"
r=0; out="$(diag_daily_set_conf 'bad' mod)" || r=$?
eq "set conf bad rc"   "$r" 1
cf="$pdir/run/modprobe.d/zz-b43next-daily-set.conf"
eq "set file empty"    "$(diag_daily_set_file_write '' mod "$cf")" ""
eq "set file empty none" "$([ -e "$cf" ] && echo yes || echo no)" no
eq "set file write"    "$(diag_daily_set_file_write 'txrate_vht=0' bcm43602_min_drv "$cf")" "daily set file written"
eq "set file content"  "$(cat "$cf")" "options bcm43602_min_drv txrate_vht=0"
eq "set file remove"   "$(diag_daily_set_file_remove "$cf")" "daily set file removed"
eq "set file gone"     "$([ -e "$cf" ] && echo yes || echo no)" no
eq "set file remove again" "$(diag_daily_set_file_remove "$cf")" ""
eq "set check empty"   "$(diag_daily_set_check '' "$pdir")" ""
printf '0\n' > "$pdir/txrate_vht"
eq "set check ok"      "$(diag_daily_set_check 'txrate_vht=0' "$pdir")" "daily set txrate_vht=0 readback=0
daily set arm_valid: yes"
r=0; out="$(diag_daily_set_check 'amsdu=1' "$pdir")" || r=$?
eq "set check mismatch" "$out" "daily set amsdu=1 readback=3 mismatch
daily set arm_valid: no"
eq "set check mismatch rc" "$r" 1
r=0; out="$(diag_daily_set_check 'nope=1' "$pdir/missing")" || r=$?
eq "set check missing" "$out" "daily set nope=1 readback=- mismatch
daily set arm_valid: no"
eq "set check missing rc" "$r" 1
rm -rf "$pdir"
exit "$fail"
