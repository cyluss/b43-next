# Default route guard for probe-step3.sh (#18, #23). Sourced, no side effects.

# Read `ip -4 route show default` text on stdin. Print the sorted device
# set, one device per line.
route_devs() {
  awk '{ for (i = 1; i < NF; i++) if ($i == "dev") print $(i + 1) }' | sort -u
}

# route_devs_invalid DEV START_TEXT NOW_TEXT: exit 0 (invalid) when DEV holds
# a default route now, or DEV joined or left the device set. Metric changes
# and changes of other devices keep the arm valid (exit 1).
route_devs_invalid() {
  local dev="$1" start_in=no now_in=no
  if printf '%s\n' "$2" | route_devs | grep -qx -e "$dev"; then start_in=yes; fi
  if printf '%s\n' "$3" | route_devs | grep -qx -e "$dev"; then now_in=yes; fi
  [ "$now_in" = yes ] || [ "$start_in" != "$now_in" ]
}
