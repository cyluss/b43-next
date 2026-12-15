#!/usr/bin/env bash
# #96: one macOS Recovery attach capture for the grid in
# docs/bcm43602/plans/2026-12-13-96-mac-captures.md.
# Usage: run_mac_capture.sh OUT_DIR AP_HOST CELL   (CELL e.g. S1p1-ch36)
# HARDWARE EXPERIMENT: the card goes to the VM. Needs the user's approval per run.
# It does not set the AP channel and does not reboot. It reuses the
# bcm43602-driver recapture wrapper (BCM_TREE, default the 1570 worktree).
set -euo pipefail
if [[ $# -ne 3 ]]; then
  echo "usage: run_mac_capture.sh OUT_DIR AP_HOST CELL" >&2
  exit 2
fi
out_dir="$1"
ap_host="$2"
cell="$3"
bcm_tree="${BCM_TREE:-/home/kang/worktree/bcm43602-driver/work/1570-vfio-recapture}"
wrapper="$bcm_tree/tools/qemu_macos/invoke_vm_vfio_recapture.sh"
[[ -x "$wrapper" || -f "$wrapper" ]] || { echo "missing $wrapper" >&2; exit 1; }
mkdir -p "$out_dir"
out_dir="$(cd "$out_dir" && pwd)"
# arrival record for H40: boot ID and uptime before the capture
{
  echo "cell=$cell"
  echo "boot_id=$(cat /proc/sys/kernel/random/boot_id)"
  echo "uptime_s=$(cut -d' ' -f1 /proc/uptime)"
  echo "start_epoch_s=$(date +%s)"
} > "$out_dir/capture_condition.txt"
bash -euo pipefail "$wrapper" "$out_dir" "$ap_host" 2>&1 | tee "$out_dir/recapture.log"
echo "end_epoch_s=$(date +%s)" >> "$out_dir/capture_condition.txt"
