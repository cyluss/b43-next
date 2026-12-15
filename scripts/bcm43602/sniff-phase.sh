# Monitor capture of one speed_run phase, for the fork and the reference
# driver (#37, #43). Sourced by probe-step3.sh after sniff-summary.sh.
# Needs sniff_sample and sniff_summary, and SNIFF_HOST, SNIFF_OUT,
# SNIFF_AP (AP address) and SNIFF_DUT (test device address). Addresses are
# never printed: sniff_sample and sniff_summary mask them.

SNIFF_PID=""

# Start the capture of phase $1 for $2 seconds in the background.
# No capture when SNIFF_HOST is empty.
sniff_phase_start() {
  local phase="$1" len_s="$2"
  SNIFF_PID=""
  [ -n "${SNIFF_HOST:-}" ] || return 0
  sniff_sample "$phase" "$len_s" "$SNIFF_DUT" "$SNIFF_AP" "$SNIFF_OUT" &
  SNIFF_PID=$!
}

# Wait for the running capture. Call it in the shell that started the capture
# (not in a pipe or a command substitution). Sets SNIFF_DONE to yes when a
# capture ran.
SNIFF_DONE=no
sniff_phase_wait() {
  SNIFF_DONE=no
  [ -n "$SNIFF_PID" ] || return 0
  wait "$SNIFF_PID" || true
  SNIFF_PID=""
  SNIFF_DONE=yes
}

# Print the summary line of phase $1 when a capture ran.
sniff_phase_line() {
  [ "$SNIFF_DONE" = yes ] || return 0
  sniff_summary "$1" "$SNIFF_OUT"
}

# Print the AP address (the BSSID) that interface $1 is connected to.
sniff_link_ap() {
  iw dev "$1" link 2>/dev/null | sed -n 's/^Connected to \([0-9a-fA-F:]*\).*/\1/p' | head -n 1
}
