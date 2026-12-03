#!/usr/bin/env bash
# Render headless Wayland + Vulkan (lavapipe) screenshots of Craft2Exile's Zed GPUI workbench.
set -euo pipefail

mkdir -p exports/screenshots /tmp/xdg-runtime
chmod 700 /tmp/xdg-runtime

capture_tab() {
  local tab="$1"
  local out="$2"
  local build_idx="${3:-0}"

  export XDG_RUNTIME_DIR=/tmp/xdg-runtime
  export WLR_BACKENDS=headless
  export WLR_RENDERER=pixman
  export WLR_LIBINPUT_NO_DEVICES=1
  export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.x86_64.json

  cat << 'SWAYCFG' > /tmp/c2e_sway.cfg
output HEADLESS-1 resolution 1500x920
default_border none
SWAYCFG

  sway -c /tmp/c2e_sway.cfg >/tmp/c2e_sway.log 2>&1 &
  local sway_pid=$!
  sleep 1.5

  export WAYLAND_DISPLAY
  WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR"/wayland-* | head -n 1 | xargs basename)

  ./bin/craft2exile-gpui --tab "$tab" --build-index "$build_idx" >/tmp/c2e_gpui_${tab}.log 2>&1 &
  local app_pid=$!

  sleep 7
  grim "$out"
  kill "$app_pid" "$sway_pid" 2>/dev/null || true
  sleep 1
}

capture_tab passive exports/screenshots/gpui_passive_tree.png 2
capture_tab gear exports/screenshots/gpui_gear_crafting.png 0
capture_tab ablations exports/screenshots/gpui_ablation_waterfall.png 0
capture_tab atlas exports/screenshots/gpui_atlas_tree.png 0
