#!/usr/bin/env bash
# Rank wl_fingerprint.tsv rows for BCM43602 NIC mode (b43-next #105).
# Order: wl modules first, then d11ucode49, then 43602/43ba markers.
# dhd rows are FullMAC and go last with a mark.
set -euo pipefail

tsv="${1:?usage: rank_wl.sh wl_fingerprint.tsv}"

awk -F'\t' -v OFS='\t' '
NR == 1 { for (i = 1; i <= NF; i++) c[$i] = i; print "rank_key", "mode", $0; next }
{
	name = $c["modinfo_name"]
	is_dhd = (name ~ /^dhd/)
	is_wl = (name ~ /^wl/)
	mode = is_dhd ? "FullMAC" : (is_wl ? "NIC" : "other")
	k1 = is_wl ? 0 : (is_dhd ? 2 : 1)
	k2 = ($c["has_d11ucode49"] > 0) ? 0 : 1
	k3 = ($c["has_43602"] > 0 || $c["has_43ba"] > 0) ? 0 : 1
	print k1 k2 k3, mode, $0
}' "$tsv" | { IFS= read -r head; printf '%s\n' "$head"; sort -t$'\t' -k1,1 -k2,2; }
