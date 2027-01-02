#!/usr/bin/env bash
# Checks the Godot addon in a throwaway project, on the demo level and a freshly generated tank.
# Usage: tools/test_godot_addon.sh <godot> <blender>
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GODOT="$1"; BLENDER="$2"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cp -r "$ROOT/godot/addons" "$WORK/"
cp -r "$ROOT/examples/godot_dungeon_demo/level" "$WORK/"
rm -f "$WORK"/level/*.import
cp "$ROOT/tests/godot/test.gd" "$WORK/"
printf 'config_version=5\n' > "$WORK/project.godot"
cat > "$WORK/tank.py" <<PY
import sys, bpy
sys.path.insert(0, "$ROOT")
import game_level_architect as g
g.register()
g.export_vehicle(bpy.context, g.build_vehicle(bpy.context, 'TANK'), "$WORK/tank.glb")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
g.export_vehicle(bpy.context, g.build_vehicle(bpy.context, 'CAR'), "$WORK/drive_car.glb")
for preset in ('SEDAN', 'V_TANK', 'TRUCKCAB', 'AIRBOAT', 'SEAPLANE', 'SUB', 'FUTURE', 'WALKER'):                   # drawn vehicles, as Export .glb writes them
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.context.scene.gla_skel_preset = preset
    bpy.ops.object.gla_skel_new()
    bpy.ops.object.gla_skel_generate()
    bpy.ops.object.gla_skel_export(filepath="$WORK/drive_%s.glb" % preset.lower())
PY
"$BLENDER" -b --factory-startup -P "$WORK/tank.py" > /dev/null
"$GODOT" --headless --path "$WORK" --import > /dev/null 2>&1
"$GODOT" --headless --path "$WORK" -s test.gd
# the human demo: its copy of gla_model.gd is the addon's, and it walks with its springs
cmp "$ROOT/godot/addons/gla_import/gla_model.gd" "$ROOT/examples/godot_human_demo/gla_model.gd" || { echo "examples/godot_human_demo/gla_model.gd differs from the addon's: copy it"; exit 1; }
DEMO="$(mktemp -d)"
cp -r "$ROOT/examples/godot_human_demo/." "$DEMO/"
"$GODOT" --headless --path "$DEMO" --import > /dev/null 2>&1
"$GODOT" --headless --path "$DEMO" -- --selftest 2>&1 | grep SELFTEST
rm -rf "$DEMO"
