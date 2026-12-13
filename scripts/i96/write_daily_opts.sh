#!/usr/bin/env bash
# #96: write the daily driver options to one line, for the guest.
#   write_daily_opts.sh OUT_FILE
# expected_mac stays in the file: without it the driver skips the channel
# stage and radio init (d11_channel.c; run 14639). User approval 2026-12-14
# ("승인"): keep it in the file, never print it. The file is mode 600.
# Prints only the option names, never the values.
set -euo pipefail
OUT=$1
CONF=/etc/modprobe.d/bcm43602-daily.conf
umask 077
sed -n 's/^options[[:space:]]\+bcm43602_min_drv[[:space:]]\+//p' "$CONF" \
  | tr -s ' \t' '\n\n' | sed '/^$/d' | tr '\n' ' ' | sed 's/ $//' > "$OUT"
[ -s "$OUT" ] || { echo "no options found in $CONF" >&2; exit 1; }
echo "options: $(tr ' ' '\n' < "$OUT" | cut -d= -f1 | tr '\n' ' ')"
