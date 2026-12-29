# ------------------------------------------------------------------------------
# Draw a vehicle: stations and sockets in, a shell with parts out
# ------------------------------------------------------------------------------
import bmesh as _bm_mod
print("\n--- Designer ---")
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_world_low = lambda o: min((o.matrix_world @ v.co).z for v in o.data.vertices)
_world_x = lambda o: [(o.matrix_world @ v.co).x for v in o.data.vertices]
for _preset, *_rest in addon.PRESET_ITEMS:
    _sk = addon.new_skeleton(bpy.context, _preset)
    _m = addon.build_design(bpy.context, _sk)
    _body = bpy.data.objects["Body"]
    _bm = _bm_mod.new()
    _bm.from_mesh(_body.data)
    _open = sum(1 for e in _bm.edges if len(e.link_faces) != 2)
    _vol = _bm.calc_volume(signed=True)
    _bm.free()
    check("Designer %s: a closed shell facing out, with vertex colours" % _preset.lower(),
          _m is not None and _open == 0 and _vol > 0.3 and "Col" in _body.data.color_attributes, "open %d volume %.2f" % (_open, _vol))
    _xs = _world_x(_body)
    check("Designer %s: the shell is symmetric left to right" % _preset.lower(), abs(max(_xs) + min(_xs)) < 1e-4, "%.4f %.4f" % (max(_xs), min(_xs)))
    _wheels = [o for o in bpy.data.objects if o.name.startswith("Wheel_")]
    if _preset in ('SPORTS', 'SEDAN', 'BUS'):
        check("Designer %s: four wheels (mirrored) that stand on the ground" % _preset.lower(),
              len(_wheels) == 4 and all(abs(_world_low(w)) < 1e-3 for w in _wheels), "%d wheels, lows %s" % (len(_wheels), [round(_world_low(w), 3) for w in _wheels]))
    for _o in list(bpy.data.objects):
        bpy.data.objects.remove(_o, do_unlink=True)

_sk = addon.new_skeleton(bpy.context, 'SEDAN')
_m1 = addon.build_design(bpy.context, _sk)
_m1_name = _m1.name
_names = sorted(o.name for o in bpy.data.objects if o.get("gla_part"))
check("Designer: sedan parts are named and mirrored (2 doors each side, 2 lights each side)",
      sum(n.startswith("Door_") for n in _names) == 4 and sum(n.startswith("Light_") for n in _names) == 4, str(_names))
_door = bpy.data.objects["Door_L1"]
check("Designer: a door hangs on its front edge, on the side of the shell",
      _door.parent.name == "Body" and _door.location.x > 0.5 and abs(_door.location.y - (-0.35 - 0.45)) < 1e-3, str(tuple(_door.location)))
_wide0 = max(_world_x(bpy.data.objects["Body"]))
for _c in _sk.children:
    if _c.get("gla_station") is not None:
        _c.scale.x *= 1.3
_m2 = addon.build_design(bpy.context, _sk)
_wide1 = max(_world_x(bpy.data.objects["Body"]))
check("Designer: stretching the stations widens the shell, and Generate again replaces the model",
      _wide1 > _wide0 * 1.2 and sum(1 for o in bpy.data.objects if o.get("gla_design_model")) == 1 and _m1_name == _m2.name,
      "%.2f -> %.2f" % (_wide0, _wide1))
_bm = _bm_mod.new()
_bm.from_mesh(bpy.data.objects["Body"].data)
_va = _bm.calc_volume(signed=True)
_bm.free()
for _c in _sk.children:
    if _c.get("gla_station") is not None:
        _c["gla_round"] = 6.0
_boxy = addon.build_design(bpy.context, _sk)
_bm = _bm_mod.new()
_bm.from_mesh(bpy.data.objects["Body"].data)
_vb = _bm.calc_volume(signed=True)
_bm.free()
check("Designer: a higher roundness exponent makes a boxier (bigger) shell", _vb > _va * 1.05, "%.2f -> %.2f" % (_va, _vb))

for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_sk = addon.new_skeleton(bpy.context, 'AIRBOAT')
_sk.children[-1]["gla_blades"] = 5 if _sk.children[-1].get("gla_socket") == 'PROPELLER' else 3
_m = addon.build_design(bpy.context, _sk)
_prop = bpy.data.objects["Propeller_C1"]
check("Designer: a propeller is a part of its own at its socket, blades included",
      abs(_prop.location.y - 2.75) < 1e-3 and len(_prop.data.polygons) > 20, "%d faces" % len(_prop.data.polygons))

# running gear: tracks, skis, rail bogies, legs stand on the ground and have jointed child parts
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_low = lambda name: _world_low(bpy.data.objects[name])
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'TRACKED'))
check("Designer tracked: two tracks with two sprockets each, resting on the ground",
      sorted(o.name for o in bpy.data.objects if o.name.startswith("Track_") and "Wheel" not in o.name) == ["Track_L1", "Track_R1"]
      and bpy.data.objects["Track_L1_Wheel2"].parent.name == "Track_L1" and abs(_low("Track_L1")) < 1e-3 and abs(_low("Track_R1")) < 1e-3,
      "%.3f" % _low("Track_L1"))
_tl, _tr = bpy.data.objects["Track_L1"], bpy.data.objects["Track_R1"]
check("Designer tracked: the track length comes from gla_length", max(v.co.y for v in _tl.data.vertices) - min(v.co.y for v in _tl.data.vertices) > 5.3)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'SNOW'))
check("Designer snow sled: two skis (mirrored) on the ground and a track under the body",
      abs(_low("Ski_L1")) < 1e-3 and abs(_low("Ski_R1")) < 1e-3 and "Track_C1" in bpy.data.objects, "%.3f" % _low("Ski_L1"))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'RAILCAR'))
_rw = [o for o in bpy.data.objects if o.name.startswith("Bogie_") and "Wheel" in o.name]
check("Designer rail car: two bogies with four wheels each on the rails (1.435 m apart), and two couplings",
      len(_rw) == 8 and all(abs(_world_low(w)) < 1e-3 for w in _rw) and abs(abs(bpy.data.objects["Bogie_C1_Wheel1"].location.x) - 1.435 / 2) < 1e-3
      and sum(o.name.startswith("Coupling_") for o in bpy.data.objects) == 2, "%d wheels" % len(_rw))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'WALKER'))
_shins = [o for o in bpy.data.objects if o.name.endswith("_Shin")]
check("Designer walker: four legs, each a thigh and a shin on its knee, with the foot on the ground",
      len(_shins) == 4 and all(o.parent.name.startswith("Leg_") and abs(_world_low(o)) < 1e-3 for o in _shins), str([round(_world_low(o), 3) for o in _shins]))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# the operators
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.gla_skel_preset = 'BUS'
bpy.ops.object.gla_skel_new()
_sk = bpy.context.view_layer.objects.active
_n0 = sum(1 for c in _sk.children if c.get("gla_station") is not None)
scene.cursor.location = (0, 2.0, 1.0)
bpy.ops.object.gla_skel_station()
_n1 = sum(1 for c in _sk.children if c.get("gla_station") is not None)
scene.gla_skel_socket = 'COUPLING'
scene.cursor.location = (0, 5.6, 0.6)
bpy.ops.object.gla_skel_socket()
bpy.context.view_layer.objects.active = _sk
bpy.ops.object.gla_skel_generate()
_made = bpy.context.view_layer.objects.active
check("Designer operators: new skeleton, add station, add coupling, generate",
      _n1 == _n0 + 1 and _made.get("gla_design_model") == _sk.name and bpy.data.objects.get("Coupling_C1") is not None,
      "%d -> %d, %s" % (_n0, _n1, _made.name))
_glb = os.path.join(tempfile.mkdtemp(), "design.glb")
bpy.ops.object.gla_export_game_ready(filepath=_glb)
check("A drawn vehicle exports Game-Ready", os.path.exists(_glb) and os.path.getsize(_glb) > 5000)
_log = {"props": [], "ops": [], "sections": []}
scene.gla_mode, scene.gla_model_kind = 'MODELS', 'DESIGN'
try:
    addon._draw_models(_FakeLayout(_log, False), scene, bpy.context)
    _drew = True
except Exception as _exc:  # noqa
    _drew = False
    print("   draw error:", repr(_exc))
check("Designer: the Models panel draws", _drew and "object.gla_skel_generate" in str(_log["ops"]), str(_log["ops"])[:200])
scene.gla_mode, scene.gla_model_kind = 'LEVEL', 'HUMANOID'
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
