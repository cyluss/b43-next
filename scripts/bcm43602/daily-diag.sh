# Parsers for the daily-driver diagnostic lines (#25). Sourced by probe-step3.sh
# and test/daily_diag.sh. Output: state words and counts only. No address and
# no MAC address is printed.

# The neighbour state words of `ip neigh show` text in $1, comma separated,
# sorted and unique. "none" when there is no entry.
diag_neigh_states() {
  local s
  s="$(printf '%s\n' "$1" | grep -o -w -E 'REACHABLE|STALE|DELAY|PROBE|FAILED|INCOMPLETE|PERMANENT|NOARP' \
    | sort -u | paste -s -d ',' - || true)"
  printf '%s\n' "${s:-none}"
}

# "authorized=X rx_packets=N tx_packets=N" from `iw dev X station dump` text
# in $1 (the first station). Missing values are "-".
diag_station() {
  local a rx tx
  a="$(printf '%s\n' "$1" | sed -n 's/^[[:space:]]*authorized:[[:space:]]*\([a-z]*\).*/\1/p' | head -n 1)"
  rx="$(printf '%s\n' "$1" | sed -n 's/^[[:space:]]*rx packets:[[:space:]]*\([0-9]*\).*/\1/p' | head -n 1)"
  tx="$(printf '%s\n' "$1" | sed -n 's/^[[:space:]]*tx packets:[[:space:]]*\([0-9]*\).*/\1/p' | head -n 1)"
  printf 'authorized=%s rx_packets=%s tx_packets=%s\n' "${a:--}" "${rx:--}" "${tx:--}"
}

# "yes" when the address $2 (with or without /prefix) is in `ip -4 addr show`
# text $1, else "no".
diag_addr_present() {
  local want="${2%/*}"
  if printf '%s\n' "$1" | grep -q -F -e "inet $want/"; then echo yes; else echo no; fi
}

# "name=value" lines for each readable file in the module parameter directory
# $1 (for example /sys/module/NAME/parameters), sorted by name (#29). Prints
# "none" when the directory is missing or empty.
diag_module_params() {
  local dir="$1" f n=0
  if [ -d "$dir" ]; then
    for f in "$dir"/*; do
      [ -f "$f" ] && [ -r "$f" ] || continue
      printf '%s=%s\n' "$(basename "$f")" "$(cat "$f" 2>/dev/null || true)"
      n=$((n + 1))
    done
  fi
  [ "$n" -gt 0 ] || echo none
}

# One diagnostic line for interface $1 after step $2, daily unit $3, station
# address $4. Format: daily diag after=STEP addr present: yes/no neigh=...
# authorized=... rx_packets=N tx_packets=N iwd=STATE unit=STATE
diag_daily_line() {
  local dev="$1" step="$2" unit="$3" addr="$4" a n s
  a="$(diag_addr_present "$(ip -4 addr show dev "$dev" 2>&1 || true)" "$addr")"
  n="$(diag_neigh_states "$(ip neigh show dev "$dev" 2>&1 || true)")"
  s="$(diag_station "$(iw dev "$dev" station dump 2>&1 || true)")"
  echo "daily diag after=$step daily addr present: $a neigh=$n $s iwd=$(systemctl is-active iwd 2>&1 | head -n 1) unit=$(systemctl is-active "$unit" 2>&1 | head -n 1)"
}
