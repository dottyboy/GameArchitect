#!/usr/bin/env bash
# Exports two dressed humans with a few animations and checks them in Godot: hair strands and brows as alpha scissor,
# the eyes in the head, the animations there, the spring chains simulated (GLA_SPRINGS=0 exports without); saves frames (walk, run, sit, cheer, idle; front and back) as shot_*.png.
#   tools/godot_human_check/run.sh <blender> <godot> <animation library.glb> [work dir]
# Needs MPFB in BLENDER_USER_RESOURCES (see tools/test_human.sh) and a display for the frames (run under xvfb-run -a).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BLENDER="$1"; GODOT="$2"; LIB="$3"; WORK="${4:-$(mktemp -d)}"
mkdir -p "$WORK"
cp "$HERE/check.gd" "$WORK/"
cp "$HERE/../../godot/addons/gla_import/gla_model.gd" "$WORK/"      # GlaModel.add_springs
printf 'config_version=5\n[display]\nwindow/size/viewport_width=900\nwindow/size/viewport_height=600\n' > "$WORK/project.godot"
"$BLENDER" -b -P "$HERE/export.py" -- "$HERE/../../game_level_architect" "$LIB" "$WORK" | grep EXPORTED
"$GODOT" --headless --path "$WORK" --import > /dev/null 2>&1 || true
"$GODOT" --path "$WORK" --rendering-driver opengl3 -s check.gd 2>&1 | grep -E '^\[(PASS|FAIL)\]|GODOT CHECK'
echo "frames in $WORK"
