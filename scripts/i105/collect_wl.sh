#!/usr/bin/env bash
# Collect Linux wl*/dhd* kernel modules from public packages and write one
# fingerprint row per file (b43-next #105). Black-box only: file, readelf,
# modinfo, strings. No binary leaves the temp dir.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sources="${1:-$here/sources.tsv}"
out_dir="${AJOB_OUT_DIR:?AJOB_OUT_DIR must be set}"
mkdir -p "$out_dir"
work="$(mktemp -d "${TMPDIR:-/tmp}/i105.XXXXXX")"
trap 'rm -rf "$work"' EXIT

fp="$out_dir/wl_fingerprint.tsv"
err="$out_dir/errors.tsv"
printf 'source_id\tfile_path\tfile_sha256\tarch\telf_machine\tmodinfo_name\tvermagic\tkernel_release\thas_d11ucode49\thas_43602\thas_43ba\thas_d11ucode_list\tsize_bytes\tobj_kind\n' >"$fp"
printf 'source_id\tstage\tmessage\n' >"$err"

log_err() { printf '%s\t%s\t%s\n' "$1" "$2" "$3" >>"$err"; }

# Record which unpack tools exist on this host (job 14655: unzip was missing).
for tool in unzip bsdtar python3 unsquashfs binwalk; do
	if command -v "$tool" >/dev/null 2>&1; then echo "tool $tool: yes"; else echo "tool $tool: missing"; log_err - tools "missing: $tool"; fi
done

unzip_any() {
	# $1 zip, $2 dest. unzip, else bsdtar, else Python zipfile.
	if command -v unzip >/dev/null 2>&1; then unzip -qq -o "$1" -d "$2"
	elif command -v bsdtar >/dev/null 2>&1; then bsdtar -xf "$1" -C "$2"
	else python3 -I -m zipfile -e "$1" "$2"; fi
}

carve_squashfs() {
	# $1 image (.trx/.chk/.w), $2 dest. Find the first squashfs magic "hsqs" and unsquashfs from there.
	local off
	off="$(LC_ALL=C grep -obUa hsqs "$1" | head -n1 | cut -d: -f1 || true)"
	[[ -n "$off" ]] || return 1
	dd if="$1" of="$2.sqfs" bs=1M iflag=skip_bytes skip="$off" status=none || return 1
	unsquashfs -no-progress -f -d "$2/sqfs" "$2.sqfs" >/dev/null 2>&1; local rc=$?
	rm -f "$2.sqfs"
	return $rc
}
clean() { tr '\t\n' '  ' <<<"$1"; }

expected_sha() {
	# $1 = sha256 column, $2 = url. Supports "-", a hex digest, or sumfile:URL.
	local col="$1" url="$2" name
	case "$col" in
	-) echo "" ;;
	sumfile:*)
		name="$(basename "$url")"
		curl -fsSL --retry 2 "${col#sumfile:}" | awk -v n="$name" '{f=$2; sub(/^\*/,"",f)} f==n && !d {print $1; d=1}'
		;;
	*) echo "$col" ;;
	esac
}

# Unpack $1 into dir $2, recursively for nested archives and images.
unpack() {
	local f="$1" d="$2" t
	mkdir -p "$d"
	t="$(file -b "$f")"
	case "$t" in
	*Zip\ archive*) unzip_any "$f" "$d" || return 1 ;;
	*gzip\ compressed*|*XZ\ compressed*|*bzip2\ compressed*|*POSIX\ tar*|*tar\ archive*)
		tar -xf "$f" -C "$d" 2>/dev/null || return 1 ;;
	*Squashfs*) unsquashfs -no-progress -f -d "$d/sqfs" "$f" >/dev/null 2>&1 || return 1 ;;
	*jffs2*|*JFFS2*) return 2 ;;
	*)
		# TRX/CHK/.w images: carve the squashfs; binwalk only as a fallback if installed.
		carve_squashfs "$f" "$d" && return 0
		command -v binwalk >/dev/null 2>&1 || return 1
		binwalk -q -e -C "$d" "$f" >/dev/null 2>&1 || return 1 ;;
	esac
}

expand_tree() {
	# Unpack every archive/image under $2 up to depth 4. $1 = source_id.
	local sid="$1" root="$2" pass f t rc
	for pass in 1 2 3 4; do
		local found=0
		while IFS= read -r -d '' f; do
			t="$(file -b "$f")"
			case "$t" in
			*Zip\ archive*|*gzip\ compressed*|*XZ\ compressed*|*bzip2\ compressed*|*POSIX\ tar*|*Squashfs*|*jffs2*|*JFFS2*|*firmware*|*TRX*|data)
				# .chk and .trx images show as "data" or firmware; skip small data files
				if [[ "$t" == data && $(stat -c %s "$f") -lt 1048576 ]]; then continue; fi
				rc=0; unpack "$f" "$f.x" || rc=$?
				if [[ $rc -eq 2 ]]; then log_err "$sid" unpack "jffs2 skipped: ${f#"$root"/}"
				elif [[ $rc -ne 0 ]]; then log_err "$sid" unpack "failed: ${f#"$root"/}"; fi
				rm -f "$f"; found=1 ;;
			esac
		done < <(find "$root" -type f -not -name '*.ko' -print0)
		[[ $found -eq 0 ]] && break
	done
}

count() { local n; n="$(strings -a "$2" | awk -v p="$1" 'index($0,p){c++} END{print c+0}')"; echo "$n"; }

fingerprint() {
	local sid="$1" root="$2" ko="$3" kind="$4" rel sha elf mach name vm kr u49 m602 mba ulist size arch
	rel="${ko#"$root"/}"
	sha="$(sha256sum "$ko" | awk '{print $1}')"
	elf="$(file -b "$ko")"
	mach="$(readelf -h "$ko" 2>/dev/null | awk -F: '/Machine:/{gsub(/^ +/,"",$2); print $2}')"
	case "$elf" in
	*x86-64*) arch=x86_64 ;; *80386*) arch=i386 ;; *ARM\ aarch64*|*aarch64*) arch=aarch64 ;;
	*ARM*) arch=arm ;; *MIPS*) arch=mips ;; *) arch=unknown ;;
	esac
	name="$(modinfo -F name "$ko" 2>/dev/null || true)"
	if [[ -z "$name" ]]; then name="$(basename "$ko")"; name="${name%.ko}"; name="${name%_shipped}"; name="${name%.o}"; fi
	vm="$(modinfo -F vermagic "$ko" 2>/dev/null || true)"
	kr="${vm%% *}"
	u49="$(count d11ucode49 "$ko")"
	m602="$(count 43602 "$ko")"
	mba="$(count 43ba "$ko")"
	ulist="$(strings -a "$ko" | awk 'match($0,/d11ucode[0-9]+/){print substr($0,RSTART,RLENGTH)}' | sort -u -V | paste -sd, -)"
	size="$(stat -c %s "$ko")"
	printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
		"$sid" "$(clean "$rel")" "$sha" "$arch" "$(clean "$mach")" "$(clean "$name")" "$(clean "$vm")" \
		"${kr:--}" "$u49" "$m602" "$mba" "${ulist:--}" "$size" "$kind" >>"$fp"
}

while IFS=$'\t' read -r sid url shacol kind arch note; do
	[[ "$sid" == source_id || -z "$sid" || "$sid" == \#* ]] && continue
	sdir="$work/$sid"
	mkdir -p "$sdir/x"
	dl="$sdir/pkg"
	if ! curl -fsSL --retry 2 --max-time 1800 -o "$dl" "$url"; then
		log_err "$sid" download "curl failed: $url"; rm -rf "$sdir"; continue
	fi
	want="$(expected_sha "$shacol" "$url" || true)"
	if [[ -n "$want" ]]; then
		got="$(sha256sum "$dl" | awk '{print $1}')"
		if [[ "$got" != "$want" ]]; then
			log_err "$sid" sha256 "mismatch want $want got $got"; rm -rf "$sdir"; continue
		fi
	elif [[ "$shacol" != - ]]; then
		log_err "$sid" sha256 "no digest found in sum file; continuing unchecked"
	fi
	rc=0; unpack "$dl" "$sdir/x" || rc=$?
	rm -f "$dl"
	if [[ $rc -ne 0 ]]; then log_err "$sid" unpack "top-level unpack rc=$rc"; fi
	expand_tree "$sid" "$sdir/x"
	n=0
	while IFS= read -r -d '' ko; do
		b="$(basename "$ko")"
		if [[ "$b" == *.ko ]]; then
			if [[ "$b" == wl* || "$b" == dhd* ]] || strings -a "$ko" | awk '/wl_/{f=1} END{exit !f}'; then
				fingerprint "$sid" "$sdir/x" "$ko" ko; n=$((n + 1))
			fi
		else
			# broadcom-sta ships the blob as lib/wlc_hybrid.o_shipped: an ELF relocatable, not a .ko.
			if file -b "$ko" | awk '/ELF/ && /relocatable/{f=1} END{exit !f}'; then
				fingerprint "$sid" "$sdir/x" "$ko" o_shipped; n=$((n + 1))
			fi
		fi
	done < <(find "$sdir/x" -type f \( -name '*.ko' -o -name '*.o_shipped' -o -name 'wl*.o' -o -name 'wlc*.o' \) -print0)
	[[ $n -eq 0 ]] && log_err "$sid" find "no wl/dhd module found"
	rm -rf "$sdir"
done <"$sources"

echo "rows: $(($(wc -l <"$fp") - 1))  errors: $(($(wc -l <"$err") - 1))"
