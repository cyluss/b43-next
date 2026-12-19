# Parsers for the reference driver diagnostic lines (#25). Sourced by probe-step3.sh
# and test/ref_diag.sh. Output: state words and counts only. No address and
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
      printf '%s=%s\n' "$(basename "$f")" "$(cat "$f" 2>/dev/null || true)" | diag_mask_mac
      n=$((n + 1))
    done
  fi
  [ "$n" -gt 0 ] || echo none
}

# Masks MAC-like values (xx:xx:xx:xx:xx:xx) on stdin, as kernel.log (#31).
diag_mask_mac() {
  sed -E 's/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/xx:xx:xx:xx:xx:xx/g'
}

# REF_SET parser (#31): comma list "name=value,..." in $1. Prints one
# "name value" line per pair. Exit 1 and no output when a pair is malformed
# (empty name, no "=", or a name outside [A-Za-z0-9_]). Empty $1: no output.
diag_ref_set_parse() {
  local list="$1" pair name val out=""
  [ -n "$list" ] || return 0
  local IFS=','
  for pair in $list; do
    case "$pair" in *=*) ;; *) return 1 ;; esac
    name="${pair%%=*}"
    val="${pair#*=}"
    [[ "$name" =~ ^[A-Za-z0-9_]+$ ]] || return 1
    out+="$name $val"$'\n'
  done
  printf '%s' "$out"
}

# The modprobe options line for module $2 from REF_SET $1:
# "options MODULE NAME=VALUE ...". Exit 1 when malformed. Empty $1: no output.
diag_ref_set_conf() {
  local pairs name val line
  [ -n "$1" ] || return 0
  pairs="$(diag_ref_set_parse "$1")" || return 1
  line="options $2"
  while read -r name val; do
    [ -n "$name" ] && line+=" $name=$val"
  done <<< "$pairs"
  printf '%s\n' "$line"
}

# Writes the options line of REF_SET $1 for module $2 to file $3 and logs
# "ref set file written". Empty $1: no file, no output. Exit 1 when malformed.
diag_ref_set_file_write() {
  local line
  [ -n "$1" ] || return 0
  if ! line="$(diag_ref_set_conf "$1" "$2")"; then
    echo "ref set: malformed REF_SET mismatch"
    return 1
  fi
  mkdir -p "$(dirname "$3")"
  printf '%s\n' "$line" > "$3"
  echo "ref set file written"
}

# Removes file $1 when it exists and logs "ref set file removed".
diag_ref_set_file_remove() {
  if [ -e "$1" ]; then
    rm -f "$1"
    echo "ref set file removed"
  fi
}

# Checks REF_SET $1 against the module parameter directory $2 (values set
# at load time, #31). Prints
# "ref set NAME=VALUE readback=READ" per pair, with " mismatch" when the
# readback differs. Last line "ref set arm_valid: yes|no". Exit 1 when the
# list is malformed or a pair mismatches. Empty $1: no output, exit 0.
diag_ref_set_check() {
  local list="$1" dir="$2" pairs name val rb bad=0
  [ -n "$list" ] || return 0
  if ! pairs="$(diag_ref_set_parse "$list")"; then
    echo "ref set: malformed REF_SET mismatch"
    echo "ref set arm_valid: no"
    return 1
  fi
  while read -r name val; do
    [ -n "$name" ] || continue
    rb="$(cat "$dir/$name" 2>/dev/null || echo '-')"
    if [ "$rb" = "$val" ]; then
      echo "ref set $name=$val readback=$rb"
    else
      echo "ref set $name=$val readback=$rb mismatch"
      bad=1
    fi
  done <<< "$pairs"
  if [ "$bad" = 0 ]; then echo "ref set arm_valid: yes"; return 0; fi
  echo "ref set arm_valid: no"
  return 1
}

# The radio check before an arm (#217). Reads the kernel log from the last start
# of the ref unit $1. Prints one line. Exit 1 when the log has a calibration
# "busy timeout" (the radio is left broken) or when the log cannot be read.
# It reads the log only and does not touch the card.
diag_radio_check() {
  local since log n
  since="$(systemctl show --timestamp=unix -P InactiveExitTimestamp "$1" 2>/dev/null || true)"
  if [[ ! "$since" =~ ^@[0-9]+$ ]]; then
    echo "ref radio check: no start time of the ref unit"
    return 1
  fi
  if ! log="$(journalctl -k --since "$since" --no-pager 2>/dev/null)"; then
    echo "ref radio check: kernel log not readable"
    return 1
  fi
  n="$(printf '%s\n' "$log" | grep -c -e 'AC-PHY: .*busy timeout' || true)"
  echo "ref radio check: busy_timeout_count=$n"
  [ "$n" = 0 ]
}

# One diagnostic line for interface $1 after step $2, ref unit $3, station
# address $4. Format: ref diag after=STEP addr present: yes/no neigh=...
# authorized=... rx_packets=N tx_packets=N iwd=STATE unit=STATE
diag_ref_line() {
  local dev="$1" step="$2" unit="$3" addr="$4" a n s
  a="$(diag_addr_present "$(ip -4 addr show dev "$dev" 2>&1 || true)" "$addr")"
  n="$(diag_neigh_states "$(ip neigh show dev "$dev" 2>&1 || true)")"
  s="$(diag_station "$(iw dev "$dev" station dump 2>&1 || true)")"
  echo "ref diag after=$step ref addr present: $a neigh=$n $s iwd=$(systemctl is-active iwd 2>&1 | head -n 1) unit=$(systemctl is-active "$unit" 2>&1 | head -n 1)"
}
