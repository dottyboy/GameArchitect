"""Pictures of the Models mode for the README: characters, vehicles, items.

  blender -b --factory-startup -P tools/render_models.py -- <out folder> [animation library .glb]
With a library (made in Animations mode) the characters take poses from it, otherwise they stand in T-pose.
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import game_level_architect as g

args = sys.argv[sys.argv.index("--") + 1:]
OUT, LIBRARY = args[0], args[1] if len(args) > 1 else None
g.register()


def clear():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)


def shot(name, direction, centre, scale, size):
    scene = bpy.context.scene
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    look = Vector(direction).normalized()
    camera.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    camera.data.type, camera.data.ortho_scale = "ORTHO", scale
    camera.location = Vector(centre) - look * 60
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_object_outline = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.35
    scene.world = scene.world or bpy.data.worlds.new("world")
    scene.world.color = (0.32, 0.34, 0.38)
    scene.display.shading.background_type = "WORLD"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera)


green = {'primary': (0.12, 0.18, 0.06), 'secondary': (0.06, 0.05, 0.03), 'skin': (0.55, 0.33, 0.22), 'accent': (0.55, 0.35, 0.05)}
red = {'primary': (0.35, 0.04, 0.03), 'secondary': (0.05, 0.05, 0.07), 'skin': (0.45, 0.25, 0.15), 'accent': (0.7, 0.7, 0.72)}
characters = (
    (dict(pattern='PANELS', addons={'SHOULDER_PAD', 'BACKPACK'}, side='LEFT'), 'RIFLE', "aim", 0.1),
    (dict(pattern='CAMO', colours=green, bulk=1.45, shoulders=1.3, height=2.05, head=0.9, addons={'SHOULDER_PAD'}), 'LAUNCHER', "idle", 0.2),
    (dict(pattern='STRIPES', colours=red, height=1.75, addons={'HOLSTER', 'ANTENNA'}), 'PISTOL', "run", 0.3),
    (dict(pattern='PANELS', height=1.4, head=1.45, legs=0.85, four_arms=True), None, "walk", 0.4),
)
clear()
poses = []
for i, (options, weapon, clip, at) in enumerate(characters):
    rig = g.build_humanoid(bpy.context, location=(i * 1.9, 0, 0), **options)
    if weapon:
        g.equip(bpy.context, g.build_item(bpy.context, weapon), rig)
    if LIBRARY:
        g.animate_humanoid(bpy.context, rig, LIBRARY)
        tracks = rig.animation_data.nla_tracks
        if clip in tracks:
            strip = tracks[clip].strips[0]
            rig.animation_data.action = strip.action
            if hasattr(rig.animation_data, "action_slot"):
                rig.animation_data.action_slot = strip.action.slots[0]
            first, last = strip.action.frame_range
            poses.append((rig, int(first + (last - first) * at)))
# every character is frozen at its own moment of its own clip
for rig, frame in poses:
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    held = {bone.name: bone.matrix_basis.copy() for bone in rig.pose.bones}
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis = held[bone.name]
shot("models_characters.png", (0.35, 1, -0.14), (2.85, 0, 1.05), 7.8, (1400, 620))

clear()
for i, (kind, _name, _text) in enumerate(g.VEHICLE_ITEMS):
    sand = dict(colour=(0.35, 0.24, 0.09), team=(0.03, 0.1, 0.6)) if i % 2 else {}
    g.build_vehicle(bpy.context, kind, location=((i % 3) * 7.5, (i // 3) * 10, 0), seed=i, **sand)
shot("models_vehicles.png", (-0.65, 0.65, -0.45), (7.3, 4.2, 0.8), 25, (1400, 850))

clear()
for i, (kind, *_rest) in enumerate(k for k in g.ITEM_ITEMS if k[0] not in g.MACHINES):
    big = {'PISTOL': 2.5, 'SMG': 1.8, 'GRENADE': 3.0, 'KEY': 2.2, 'HEALTH': 1.6, 'AMMO': 1.6, 'ARMOR': 1.3}.get(kind, 1.0)
    g.build_item(bpy.context, kind, scale=big, location=(0, (i % 4) * 1.55, -(i // 4) * 1.05))
shot("models_items.png", (-1, 0.22, -0.18), (0, 2.25, -0.75), 6.6, (1400, 760))
clear()
for kind, x, y in (('GENERATOR', -3.2, 0), ('TURRET', 0, 0), ('CONTAINER', 4.2, 1.5)):
    g.build_item(bpy.context, kind, accent={'GENERATOR': (0.9, 0.55, 0.05), 'TURRET': (0.7, 0.05, 0.03), 'CONTAINER': (0.1, 0.3, 0.6)}[kind], location=(x, y, 0))
shot("models_machines.png", (-0.6, 0.9, -0.42), (1.6, 1.2, 1.2), 14, (1400, 620))
clear()
for i, (kind, *_rest) in enumerate(g.BUILDING_ITEMS):
    g.build_building(bpy.context, kind, accent=((0.1, 0.25, 0.6), (0.6, 0.08, 0.05))[(i // 3) % 2], location=((i % 8) * 15, -(i // 8) * 15, 0))
shot("models_buildings.png", (-0.55, 0.62, -0.56), (52, -34, 3), 150, (1600, 1000))
clear()
for i, (kind, _name, _text, group, length) in enumerate(g.CRAFT_ITEMS):
    g.build_craft(bpy.context, kind, accent=(0.1, 0.25, 0.6) if i % 2 else (0.6, 0.08, 0.05), location=((i % 6) * 36, -(i // 6) * 36, 0))
shot("models_craft.png", (-0.55, 0.62, -0.56), (90, -36, 4), 220, (1500, 700))
print("RENDERED")
