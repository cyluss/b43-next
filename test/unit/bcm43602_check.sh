#!/bin/sh
# The bcm43602 profile in ac_trace: the chip identity the harness mounts, the
# chip 0xaa52 branch of b43_phy_ac_post_rfseq_misc_setup(), the harness's
# SHA-256 and the board files of op_init.
#
# The board files are never in the tree. With B43_FW_DIR set to a directory
# that holds bcm43602_min/txgain_epa_5g_2069rev7.bin and
# bcm43602_min/femtable_femctrl2_2069rev7.bin, op_init must accept them; without
# it, the run must say that it skipped them.
#
# Usage: ./bcm43602_check.sh    (after make; exit 1 on a failed check)

set -u
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BIN=$HERE/ac_trace
fails=0
# The SROM image is the bcm43602's: only check 5 runs with it.
SROM_IMG=${B43_SROM:-}
unset B43_SROM

check() {
	if [ "$2" = "$3" ]; then
		echo "PASS $1"
	else
		echo "FAIL $1: got '$2', want '$3'"
		fails=$((fails + 1))
	fi
}

# 1. Identity, as the harness mounts it on the device, not as the profile has it.
got=$("$BIN" identity bcm43602 2>/dev/null)
check identity "$got" \
	"chip_id=0xaa52 chip_rev=0x1 pci_device=0x43ba phy_rev=18 radio_ver=0x2069 radio_rev=7 core_rev=49"

# 2. The chip 0xaa52 branch: the radar config pair on 5 GHz. The other chips
# write 0x9c40 to 0x01ec on 5 GHz and never touch 0x02e4 there.
out=$(AC_CHANNEL=36 "$BIN" post_rfseq bcm43602 2>/dev/null)
n=$(printf '%s\n' "$out" | grep -c 'PHY.WR   addr=0x01ec val=0x0002')
check "bcm43602 post_rfseq 0x01ec=0x0002" "$n" 1
n=$(printf '%s\n' "$out" | grep -c 'addr=0x02e4')
check "bcm43602 post_rfseq touches 0x02e4" "$([ "$n" -gt 0 ] && echo yes || echo no)" yes
out=$(AC_CHANNEL=36 "$BIN" post_rfseq d6220 2>/dev/null)
n=$(printf '%s\n' "$out" | grep -c 'PHY.WR   addr=0x01ec val=0x9c40')
check "d6220 post_rfseq 0x01ec=0x9c40" "$n" 1
n=$(printf '%s\n' "$out" | grep -c 'addr=0x02e4')
check "d6220 post_rfseq leaves 0x02e4" "$n" 0

# 3. SHA-256 known answers (FIPS 180-2 "abc", the empty string, two blocks).
got=$("$BIN" sha256 2>/dev/null)
check sha256 "$got" "sha256: PASS"

# 4. Board files.
if [ -n "${B43_FW_DIR:-}" ]; then
	err=$("$BIN" op_init bcm43602 2>&1 >/dev/null)
	n=$(printf '%s\n' "$err" | grep -c 'BCM43602: .*\(not loaded\|bytes, want\|SHA-256 mismatch\)')
	check "board files accepted from B43_FW_DIR" "$n" 0
else
	err=$(env -u B43_FW_DIR "$BIN" op_init bcm43602 2>&1 >/dev/null)
	n=$(printf '%s\n' "$err" | grep -c 'board files skipped: B43_FW_DIR is not set')
	check "board files skipped without B43_FW_DIR" "$([ "$n" -gt 0 ] && echo yes || echo no)" yes
	# #75: the harness, not the driver, goes on with zero tables and says so.
	n=$(printf '%s\n' "$err" | grep -c 'test: board files missing: zero txgain and femtable')
	check "harness board file fallback logged" "$([ "$n" -gt 0 ] && echo yes || echo no)" yes
	n=$(printf '%s\n' "$err" | grep -c 'test: op_init returned 0$')
	check "op_init runs without board files" "$n" 1
	echo "SKIP board file SHA-256 check: B43_FW_DIR is not set"
fi

# 5. The SROM image. With B43_SROM=FILE the profile's SROM fields come from
# bcma-next/sprom.c's rev 12 extractor run on the image: femctrl, 0 in the
# profile, is set. Without it they stay the profile's. Prints names only.
got=$("$BIN" srom_fields bcm43602 2>/dev/null | grep '^femctrl ')
check "femctrl without B43_SROM" "$got" "femctrl zero"
if [ -n "$SROM_IMG" ]; then
	got=$(B43_SROM=$SROM_IMG "$BIN" srom_fields bcm43602 2>/dev/null | grep '^femctrl ')
	check "femctrl from the B43_SROM image" "$got" "femctrl nonzero"
else
	echo "SKIP SROM image check: B43_SROM is not set"
fi

# 6. The rev 12 layout (#66), on synthetic images with made-up values.
# femctrl is at byte 0xAA (SROM11_FEM_CFG1, bits 15:11) in rev 12 too.
# A 256-word image holds words 256-511 only (the macOS trace's shape):
# word 85 of it is not the FEM word, so the harness must refuse it.
VEC=$HERE/vectors
got=$(B43_SROM=$VEC/srom_rev12_synth.txt "$BIN" srom_fields bcm43602 2>/dev/null | grep '^femctrl_value ')
check "rev 12 synthetic image femctrl" "$got" "femctrl_value 2 femctrl_sub 0"
B43_SROM=$VEC/srom_rev12_synth_upper.txt "$BIN" srom_fields bcm43602 >/dev/null 2>&1
check "rev 12 image of 256 words refused" "$?" 1

# 7. PHY 0x00ec-0x00f5 at the end of a channel setup (#67), 2.4 GHz ch1.
# The bcm43602 gets the values seen on the bus at every channel setup of
# its attach; the d6220 keeps the values of its own captures.
phy_ec_f5() {
	AC_CHANNEL=1 "$BIN" switch_channel "$1" 2>/dev/null |
		grep -E 'PHY.WR +addr=0x00(e[c-f]|f[0-5]) ' |
		sed 's/.*addr=0x00\(..\) val=0x\(....\)/\1=\2/' | tr '\n' ' '
}
check "bcm43602 PHY 0x00ec-0x00f5" "$(phy_ec_f5 bcm43602)" \
	"ec=0edb ed=01cb ee=0003 ef=0d1d f0=0192 f1=0003 f2=0c33 f3=00f3 f4=0003 f5=0076 "
check "d6220 PHY 0x00ec-0x00f5" "$(phy_ec_f5 d6220)" \
	"ec=0b54 ed=0290 ee=0004 ef=0a40 f0=0290 f1=0005 f2=0a06 f3=0240 f4=0005 f5=0080 "

# 8. The gain at 5 GHz 80 MHz (#131): the bcm43602 keeps its 20 MHz value.
gain80() {
	AC_CHANNEL=36 AC_BW=80 "$BIN" switch_channel "$1" 2>/dev/null |
		grep -E 'PHY.WR +addr=0x031[c-f] ' |
		sed 's/.*addr=0x03\(..\) val=0x\(....\)/\1=\2/' | sort -u | tr '\n' ' '
}
check "bcm43602 80 MHz gain" "$(gain80 bcm43602)" "1c=00bf 1d=00bf 1e=00bf 1f=00bf "
check "d6220 80 MHz gain" "$(gain80 d6220)" "1c=0100 1d=0100 1e=0100 1f=0100 "

[ "$fails" -eq 0 ]
