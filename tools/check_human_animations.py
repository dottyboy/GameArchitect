"""Tries every clip of an animation library (Mixamo bone names) on a dressed human body (needs MPFB) and reports what
would look wrong: a bone pointing elsewhere than the source's (beyond the fixed difference of the two rest poses), a knee
bending forwards, the body or its clothes below the floor, a hand inside the trunk. Writes report.json and three
thumbnails per clip (20, 50, 80 %) into the output folder.

  BLENDER_USER_RESOURCES=<profile with MPFB> blender -b -P tools/check_human_animations.py -- \
      game_level_architect <library.glb> <out dir> <gender 0..1>

The library is yours (it is not part of this repository). tools/test_human.sh makes a profile with MPFB."""
import bpy, sys, os, json, math, importlib.util
from mathutils import Vector

addon_dir, lib, out, gender = sys.argv[sys.argv.index("--") + 1:][:4]
gender = float(gender)
spec = importlib.util.spec_from_file_location("game_level_architect", os.path.join(addon_dir, "__init__.py"))
a = importlib.util.module_from_spec(spec); sys.modules[spec.name] = a; spec.loader.exec_module(a); a.register()
os.makedirs(out, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
ctx = bpy.context
rig = a.human_body.build_human(ctx, sliders={"gender": gender})
a.human_hair.add_hair(ctx, rig, "SHORT" if gender > 0.5 else "LONG", (0.1, 0.06, 0.03))
a.human_clothes.dress(ctx, rig, "SHIRT", "TROUSERS", "BOOTS", {"top": (0.3, 0.05, 0.05), "bottom": (0.05, 0.06, 0.15), "feet": (0.05, 0.03, 0.02)})
names = a.animate_humanoid(ctx, rig, lib)
print("CLIPS", len(names))

# the source again, to compare against
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=lib)
src = next(o for o in bpy.data.objects if o not in before and o.type == 'ARMATURE')
for o in bpy.data.objects:
    if o not in before and o.type == 'MESH':
        o.hide_render = True
src.location.x += 50.0
src_clips = {t.name: (t.strips[0].action, getattr(t.strips[0], "action_slot", None)) for t in src.animation_data.nla_tracks if t.strips}
for t in src.animation_data.nla_tracks:
    t.mute = True
short = {b.name.split(":")[-1]: b.name for b in src.data.bones}
KEY = ["Spine", "Spine2", "Neck", "Head", "LeftArm", "LeftForeArm", "LeftHand", "RightArm", "RightForeArm", "RightHand",
       "LeftUpLeg", "LeftLeg", "LeftFoot", "RightUpLeg", "RightLeg", "RightFoot"]

def dirs(arm, prefix_map):
    res = {}
    for k in KEY:
        full = prefix_map.get(k)
        if full and full in arm.pose.bones:
            pb = arm.pose.bones[full]
            res[k] = (arm.matrix_world.to_3x3() @ (pb.tail - pb.head)).normalized()
    return res

ours = {k: "mixamorig:" + k for k in KEY}
pieces = [c for c in rig.children if c.type == 'MESH']
report = {}
sc = ctx.scene
sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.color_type = 'MATERIAL'; sc.display.shading.light = 'STUDIO'
sc.render.resolution_x, sc.render.resolution_y = 180, 240
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.6
cam.location = (2.6, -3.9, 0.95); cam.rotation_euler = (math.radians(90), 0, math.radians(34))
# the two skeletons' rest poses differ a little (feet, neck): that fixed angle is not a fault of any clip
rig.data.pose_position, src.data.pose_position = 'REST', 'REST'
ctx.view_layer.update()
rest_offset = {}
_d1, _d2 = dirs(rig, ours), dirs(src, short)
for k in _d1:
    if k in _d2:
        rest_offset[k] = math.degrees(_d1[k].angle(_d2[k]))
rig.data.pose_position, src.data.pose_position = 'POSE', 'POSE'
for name in names:
    act = rig.animation_data.nla_tracks[name].strips[0].action
    a.humanoid._assign(rig, act)
    s_act, s_slot = src_clips[name]
    for pb in src.pose.bones:
        pb.matrix_basis.identity()
    a.humanoid._assign(src, s_act, s_slot)
    f0, f1 = (int(round(x)) for x in act.frame_range)
    worst = (0.0, "", 0)
    knee, floor, hands = [], 0.0, []
    for f in range(f0, f1 + 1, 3):
        sc.frame_set(f)
        ctx.view_layer.update()
        d1, d2 = dirs(rig, ours), dirs(src, short)
        for k in d1:
            if k in d2:
                ang = math.degrees(d1[k].angle(d2[k]))
                if ang > worst[0]:
                    worst = (ang, k, f)
        # knees bend backwards only: (thigh x shin) points to the character's left
        left = (rig.pose.bones["mixamorig:LeftUpLeg"].head - rig.pose.bones["mixamorig:RightUpLeg"].head).normalized()
        for side in ("Left", "Right"):
            th, sh = d1[side + "UpLeg"], d1[side + "Leg"]
            bend = math.degrees(th.angle(sh))
            if bend > 20 and th.cross(sh).normalized().dot(left) < -0.5:
                knee.append((side, f, round(bend)))
        # the lowest point of the body and its clothes
        dg = ctx.evaluated_depsgraph_get()
        low = 9.0
        for p in pieces:
            ev = p.evaluated_get(dg)
            m = ev.to_mesh()
            low = min(low, min((rig.matrix_world @ v.co).z for v in m.vertices))
            ev.to_mesh_clear()
        floor = min(floor, low)
        # a hand near the spine's line is inside the trunk
        s0, s1 = rig.pose.bones["mixamorig:Spine"].head, rig.pose.bones["mixamorig:Spine2"].tail
        for side in ("Left", "Right"):
            h = rig.pose.bones["mixamorig:%sHand" % side].head
            t = max(0.0, min(1.0, (h - s0).dot(s1 - s0) / (s1 - s0).length_squared))
            dist = (h - (s0 + (s1 - s0) * t)).length
            if dist < 0.07:
                hands.append((side, f, round(dist, 3)))
    problems = ([] if worst[0] < rest_offset.get(worst[1], 0.0) + 15 else ["bone %s %.0f deg off" % (worst[1], worst[0])]) \
        + (["knee forwards"] if knee else []) + (["below the floor"] if floor < -0.03 else []) + (["hand in the trunk"] if hands else [])
    report[name] = {"problems": problems, "frames": f1 - f0 + 1, "worst_dir_deg": round(worst[0], 1), "worst_bone": worst[1], "worst_frame": worst[2],
                    "knee_reversed": knee[:3], "lowest_z": round(floor, 3), "hand_in_trunk": hands[:3]}
    for k, frac in enumerate((0.2, 0.5, 0.8)):
        sc.frame_set(int(f0 + (f1 - f0) * frac))
        sc.render.filepath = os.path.join(out, "%s_%d.png" % (name, k))
        bpy.ops.render.render(write_still=True)
    print("CLIP", name, json.dumps(report[name]))
with open(os.path.join(out, "report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
bad = {n: r["problems"] for n, r in report.items() if r["problems"]}
print("CHECKED %d clips, %d with problems" % (len(report), len(bad)))
for n, p in sorted(bad.items()):
    print("  %s: %s" % (n, ", ".join(p)))
