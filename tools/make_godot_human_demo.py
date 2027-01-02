"""Makes the character of examples/godot_human_demo: a dressed MPFB human with spring-bone chains and two animations of
its own (idle, walk), written here so that the demo holds nothing that may not be shared.
  BLENDER_USER_RESOURCES=<profile with MPFB> blender -b -P tools/make_godot_human_demo.py
(tools/test_human.sh makes such a profile). Writes examples/godot_human_demo/character/heroine.glb."""
import math
import os
import sys

import bpy
from mathutils import Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import game_level_architect as gla  # noqa: E402

gla.register()
OUT = os.path.join(ROOT, "examples", "godot_human_demo", "character", "heroine.glb")
FPS = 30


def turn(axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 4, axis)


def pose(rig, turns):
    """Sets each bone to its rest orientation turned by `turns[name]` (a world rotation about the bone's head, on top
    of its parent's), in hierarchy order, and returns the bones it set."""
    context = bpy.context
    done = []
    for bone in sorted(rig.pose.bones, key=lambda b: len(b.parent_recursive)):
        bone.matrix_basis = Matrix.Identity(4)
    context.view_layer.update()
    total = {}
    for bone in sorted(rig.pose.bones, key=lambda b: len(b.parent_recursive)):
        short = bone.name.split(":")[-1]
        parent = total.get(bone.parent.name) if bone.parent else None
        own = turns.get(short)
        if own is None and parent is None:
            continue
        r = (parent if parent is not None else Matrix.Identity(4)) @ (own if own is not None else Matrix.Identity(4))
        total[bone.name] = r
        rest = bone.bone.matrix_local
        head = bone.head.copy() if parent is None else None
        m = r @ Matrix.Translation(-rest.translation) @ rest
        m.translation = bone.matrix.translation if head is None else rest.translation
        bone.matrix = m
        context.view_layer.update()
        done.append(bone)
    return done


def key_all(rig, frame):
    for bone in rig.pose.bones:
        bone.rotation_mode = 'QUATERNION'
        bone.keyframe_insert("rotation_quaternion", frame=frame)
        bone.keyframe_insert("location", frame=frame)


def arms_down(side_sign, swing=0.0, elbow=12.0):
    """The arm from the T-pose down beside the body, swung forward by `swing` degrees, the elbow a little bent."""
    down = turn('Y', 72 * side_sign)
    return down, turn('X', -swing), turn('X', -elbow)


def make_action(rig, name, frames, turns_at, hips_at):
    rig.animation_data_create()
    for bone in rig.pose.bones:
        bone.rotation_mode = 'QUATERNION'
    action = bpy.data.actions.new(name)
    rig.animation_data.action = action
    for f in range(frames + 1):
        t = f / frames
        pose(rig, turns_at(t))
        rig.pose.bones["mixamorig:Hips"].location = hips_at(t)
        key_all(rig, f + 1)
    rig.animation_data.action = None
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 1, action)
    if hasattr(strip, "action_slot") and action.slots:
        strip.action_slot = action.slots[0]
    track.mute = True
    action.use_fake_user = True
    return action


def idle_turns(t):
    breath = math.sin(2 * math.pi * t)
    l_down, _s, l_elbow = arms_down(1)
    r_down, _s2, r_elbow = arms_down(-1)
    return {"Spine2": turn('X', 1.5 * breath), "LeftArm": l_down, "RightArm": r_down,
            "LeftForeArm": l_elbow, "RightForeArm": r_elbow, "Head": turn('X', -0.8 * breath)}


def walk_turns(t):
    s = math.sin(2 * math.pi * t)
    c = math.cos(2 * math.pi * t)
    turns = {"Hips": turn('Z', 4 * s), "Spine1": turn('Z', -6 * s), "Spine2": turn('X', -3)}
    for side, sign, phase in (("Left", 1, 1), ("Right", -1, -1)):
        thigh = 24 * s * phase                                  # forward while positive
        swing_forward = c * phase                               # > 0 while this leg swings forward
        knee = 6 + 42 * max(0.0, swing_forward) ** 1.5
        turns[side + "UpLeg"] = turn('X', -thigh)
        turns[side + "Leg"] = turn('X', knee)
        turns[side + "Foot"] = turn('X', -0.4 * knee + 0.3 * thigh)
        down, swing, elbow = arms_down(sign, swing=-18 * s * phase, elbow=14 + 10 * max(0.0, -s * phase))
        turns[side + "Arm"] = swing @ down
        turns[side + "ForeArm"] = elbow
    return turns


def walk_hips(t):
    return (0.0, 0.0, 0.0)


scene = bpy.context.scene
scene.render.fps = FPS
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
rig = gla.human_body.build_human(bpy.context, sliders={"gender": 0.0, "age": 0.45, "weight": 0.45}, eye_colour='GREEN')
rig["gla_springs"] = True
gla.human_hair.add_hair(bpy.context, rig, 'WAIST', (0.42, 0.24, 0.09))
gla.human_clothes.dress(bpy.context, rig, 'SHIRT', 'SKIRT', 'BOOTS', {"top": (0.45, 0.06, 0.05), "bottom": (0.04, 0.07, 0.2),
                                                                      "feet": (0.06, 0.035, 0.02)})
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
make_action(rig, "idle", 3 * FPS, idle_turns, lambda t: (0.0, 0.0, 0.0))
make_action(rig, "walk", FPS, walk_turns, walk_hips)
bpy.ops.object.mode_set(mode='OBJECT')
os.makedirs(os.path.dirname(OUT), exist_ok=True)
gla.export_humanoid(bpy.context, rig, OUT)
print("WROTE", OUT, os.path.getsize(OUT))
