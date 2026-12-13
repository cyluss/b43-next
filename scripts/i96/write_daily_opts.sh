#!/usr/bin/env bash
# #96: write the daily driver options, without expected_mac, to one line.
#   write_daily_opts.sh OUT_FILE
# Prints only the option names, never the values.
set -euo pipefail
OUT=$1
CONF=/etc/modprobe.d/bcm43602-daily.conf
sed -n 's/^options[[:space:]]\+bcm43602_min_drv[[:space:]]\+//p' "$CONF" \
  | tr -s ' \t' '\n\n' | sed '/^expected_mac=/d; /^$/d' | tr '\n' ' ' | sed 's/ $//' > "$OUT"
case "$(cat "$OUT")" in *expected_mac*) echo "expected_mac left in $OUT" >&2; exit 1 ;; esac
[ -s "$OUT" ] || { echo "no options found in $CONF" >&2; exit 1; }
echo "options: $(tr ' ' '\n' < "$OUT" | cut -d= -f1 | tr '\n' ' ')"
