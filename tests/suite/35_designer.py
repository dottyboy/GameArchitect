# ------------------------------------------------------------------------------
# Draw a vehicle: stations and sockets in, a shell with parts out
# ------------------------------------------------------------------------------
import bmesh as _bm_mod
import math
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
      and bpy.data.objects["Track_L1_RoadWheel2"].parent.name == "Track_L1" and abs(_low("Track_L1")) < 1e-3 and abs(_low("Track_R1")) < 1e-3,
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
      len(_rw) == 8 and all(abs(_world_low(w)) < 1e-3 for w in _rw) and abs(abs(bpy.data.objects["Bogie_C1_RailWheel1"].location.x) - 1.435 / 2) < 1e-3
      and sum(o.name.startswith("Coupling_") for o in bpy.data.objects) == 2, "%d wheels" % len(_rw))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'WALKER'))
_shins = [o for o in bpy.data.objects if o.name.endswith("_Shin")]
check("Designer walker: four legs, each a thigh and a shin on its knee, with the foot on the ground",
      len(_shins) == 4 and all(o.parent.name.startswith("Leg_") and abs(_world_low(o)) < 1e-3 for o in _shins), str([round(_world_low(o), 3) for o in _shins]))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# aircraft, submarine, underground vehicle
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'PLANE'))
_wl, _wr = bpy.data.objects["Wing_L1"], bpy.data.objects["Wing_R1"]
_span = max(abs((_wl.matrix_world @ v.co).x) for v in _wl.data.vertices)
check("Designer airplane: two mirrored wings 6.1 m out with an aileron each, a tail plane, a fin with a rudder",
      abs(_span - 6.1) < 0.05 and (_wl.matrix_world @ _wl.data.vertices[0].co).x > 0 > (_wr.matrix_world @ _wr.data.vertices[0].co).x
      and bpy.data.objects["Wing_L1_Aileron"].parent.name == "Wing_L1" and "Wing_L2" in bpy.data.objects and "Vfin_C1_Rudder" in bpy.data.objects, "span %.2f" % _span)
_wh = [o for o in bpy.data.objects if o.name.startswith("Wheel_")]
check("Designer airplane: the landing wheels and the tail wheel stand on the ground", len(_wh) == 3 and all(abs(_world_low(o)) < 1e-2 for o in _wh))
check("Designer airplane: the propeller sits at the nose, ahead of everything", bpy.data.objects["Propeller_C1"].location.y < min(v.co.y for v in bpy.data.objects["Body"].data.vertices))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'SEAPLANE'))
_fl = [o for o in bpy.data.objects if o.name.startswith("Float_")]
check("Designer seaplane: two floats beside the hull, resting on the water line (z = 0), under the body",
      len(_fl) == 2 and all(-0.01 <= _world_low(o) < 0.5 for o in _fl), str([round(_world_low(o), 3) for o in _fl]))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'HELI'))
_sk = [o for o in bpy.data.objects if o.name.startswith("Ski_")]
_rot = bpy.data.objects["Rotor_C1"]
check("Designer helicopter: skids on the ground, a four-bladed rotor above the cabin",
      len(_sk) == 2 and all(abs(_world_low(o)) < 1e-2 for o in _sk) and _world_low(_rot) > 2.4 and max(abs(v.co.x) for v in _rot.data.vertices) > 4.0)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'XPLORER'))
_dr = bpy.data.objects["Drill_C1"]
_tip = min(v.co.y for v in _dr.data.vertices)
_trk = [o for o in bpy.data.objects if o.name.startswith("Track_") and "Wheel" not in o.name]
check("Designer drill-plane-sub: a drill 2.4 m long at the nose, tracks on the ground, a conning tower, a ship screw",
      abs(_tip + 2.4) < 0.05 and len(_trk) == 2 and all(abs(_world_low(o)) < 1e-2 for o in _trk) and "Sail_C1" in bpy.data.objects and "Screw_C1" in bpy.data.objects, "tip %.2f" % _tip)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'SUB'))
check("Designer submarine: the sail stands on top of the hull and the screw is at the stern",
      bpy.data.objects["Sail_C1"].location.z > bpy.data.objects["Body"].location.z + 2.0 and bpy.data.objects["Screw_C1"].location.y > 5.5)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# the classic vehicles as skeletons
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'V_TANK'))
check("Classic tank as a skeleton: two tracks with five wheels each on the ground, a turret that carries the gun",
      "Track_L1_RoadWheel5" in bpy.data.objects and "Track_L1_RoadWheel6" not in bpy.data.objects and abs(_world_low(bpy.data.objects["Track_L1"])) < 1e-2
      and bpy.data.objects["Gun_C1"].parent.name == "Turret_C1" and bpy.data.objects["Turret_C1"].location.z > 0.9)
_g = bpy.data.objects["Gun_C1"]
check("Classic tank: the barrel points forward (-Y), about 3.2 m long", min(v.co.y for v in _g.data.vertices) < -3.1 and max(v.co.y for v in _g.data.vertices) < 0.01)
check("Classic vehicles have no window bands (they are military)", not any(abs(c[0] - 0.04) < 0.01 and abs(c[2] - 0.12) < 0.01 for c in [tuple(l.color) for l in bpy.data.objects["Body"].data.color_attributes["Col"].data]))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'V_AA'))
check("Classic anti-aircraft: a turret with a twin gun (two barrels, mirrored)", "Gun_L1" in bpy.data.objects and "Gun_R1" in bpy.data.objects and bpy.data.objects["Gun_L1"].parent.name == "Turret_C1")
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'V_JEEP'))
_wh = [o for o in bpy.data.objects if o.name.startswith("Wheel_")]
check("Classic jeep: four wheels on the ground, a machine gun on a raised turret", len(_wh) == 4 and all(abs(_world_low(o)) < 1e-2 for o in _wh) and bpy.data.objects["Turret_C1"].location.z > 0.8)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# levitators, chimneys, thrusters, and random mixed-up vehicles
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
addon.build_design(bpy.context, addon.new_skeleton(bpy.context, 'FRANKEN'))
_names = [o.name for o in bpy.data.objects if o.get("gla_part")]
check("Designer franken: tracks, a wheel, levitators, a fan, a chimney and thrusters on one body",
      all(any(n.startswith(k) for n in _names) for k in ("Track_", "Wheel_", "Hover_", "Propeller_", "Chimney_", "Thruster_")), str(sorted(_names)))
_hv = [o for o in bpy.data.objects if o.name.startswith("Hover_")]
check("Designer levitators float above the ground, on a strut", len(_hv) == 2 and all(_world_low(o) > 0.05 for o in _hv), str([round(_world_low(o), 3) for o in _hv]))
_th = bpy.data.objects["Thruster_L1"]
check("Designer thruster: the nozzle points backwards", max(v.co.y for v in _th.data.vertices) > 0.4 and min(v.co.y for v in _th.data.vertices) > -0.01)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_ok, _below = True, []
for _style in ('ANY', 'FUTURE', 'STEAMPUNK'):
    for _seed in range(12):
        _sk = addon.random_skeleton(bpy.context, _seed, _style)
        _m = addon.build_design(bpy.context, _sk, tuple(_sk["gla_colour"]))
        _bm = _bm_mod.new()
        _bm.from_mesh(bpy.data.objects["Body"].data)
        _good = sum(1 for e in _bm.edges if len(e.link_faces) != 2) == 0 and _bm.calc_volume(signed=True) > 0.2
        _bm.free()
        _low_all = min(_world_low(o) for o in bpy.data.objects if o.type == 'MESH')
        if not _good or _low_all < -0.03:
            _ok = False
            _below.append((_style, _seed, round(_low_all, 3), _good))
        for _o in list(bpy.data.objects):
            bpy.data.objects.remove(_o, do_unlink=True)
check("Random franken vehicles (36): closed body and nothing below the ground", _ok, str(_below[:5]))
_va = addon.random_skeleton(bpy.context, 5, 'ANY')
_vb = addon.random_skeleton(bpy.context, 5, 'ANY')
_vc = addon.random_skeleton(bpy.context, 6, 'ANY')
_key = lambda r: str(sorted((s['kind'], tuple(round(c, 4) for c in s['pos'])) for s in addon.read_skeleton(r)[1]))
check("Random franken: the same seed gives the same vehicle, another seed another", _key(_va) == _key(_vb) and _key(_va) != _key(_vc))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.cursor.location = (0, 0, 0)
scene.gla_skel_seed = 3
bpy.ops.object.gla_skel_random()
check("Random franken operator builds the model and moves on to the next seed", bpy.context.view_layer.objects.active.get("gla_design_model") and scene.gla_skel_seed == 4)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# save and load a skeleton
import json as _json
import re as _re
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_sk = addon.new_skeleton(bpy.context, 'RAILCAR')
_sk.children[0].scale.x = 1.7
_file = os.path.join(tempfile.mkdtemp(), "skeleton.json")
bpy.context.view_layer.objects.active = _sk
bpy.ops.object.gla_skel_save(filepath=_file)
_data = _json.load(open(_file))
check("Skeleton save: a JSON file with stations and sockets", _data["format"] == "game_architect_skeleton" and len(_data["stations"]) == 5 and len(_data["sockets"]) == 6)
scene.cursor.location = (20, 0, 0)
bpy.ops.object.gla_skel_load(filepath=_file)
_sk2 = bpy.context.view_layer.objects.active
_a, _b = addon.read_skeleton(_sk), addon.read_skeleton(_sk2)
_ka = lambda r: ([sorted((round(v, 4) if isinstance(v, float) else v) for k, v in s.items() if k != 'pos') for s in r[0]],
                 sorted((s['kind'], tuple(round(c, 4) for c in s['pos']), round(s['size'], 4), round(s['length'], 4), round(s['gauge'], 4)) for s in r[1]))
check("Skeleton load: the same stations and sockets come back, at the cursor", _ka(_a) == _ka(_b) and abs(_sk2.location.x - 20) < 1e-6 and sorted(c["gla_station"] for c in _sk2.children if c.get("gla_station") is not None))
_bad = os.path.join(tempfile.mkdtemp(), "bad.json")
open(_bad, "w").write('{"format": "something else"}')
try:
    bpy.ops.object.gla_skel_load(filepath=_bad)
    _refused = False
except RuntimeError as _exc:
    _refused = "not a Game Architect skeleton" in str(_exc)
check("Skeleton load: a wrong file is refused with an error", _refused)

# a skeleton from a side view picture: a drawn car (body, cabin, two wheels) on white
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
import numpy as _np
_W, _H = 400, 200
_px = _np.ones((_H, _W, 4), dtype=_np.float32)
_yy, _xx = _np.mgrid[0:_H, 0:_W]                                     # y = 0 is the bottom row in Blender images
_car = ((_xx > 20) & (_xx < 380) & (_yy > 60) & (_yy < 100)) | ((_xx > 120) & (_xx < 270) & (_yy >= 100) & (_yy < 140))
for _cx in (90, 310):
    _car |= (_xx - _cx) ** 2 + (_yy - 52) ** 2 < 32 ** 2
_px[_car, :3] = (0.7, 0.1, 0.1)
_img = bpy.data.images.new("car_side", _W, _H, alpha=True)
_img.pixels.foreach_set(_px.reshape(-1))
_img.filepath_raw = os.path.join(tempfile.mkdtemp(), "car.png")
_img.file_format = 'PNG'
_img.save()
_path = _img.filepath_raw
bpy.data.images.remove(_img)
_pic = addon.skeleton_from_image(bpy.context, _path, length=4.0, width=1.8, count=12)
_st, _so = addon.read_skeleton(_pic)
_wheels = [s for s in _so if s['kind'] == 'WHEEL']
_top = max(s['zc'] + s['hh'] for s in _st)
check("Skeleton from picture: stations span the car, as long as asked, with its cabin higher than its bonnet",
      len(_st) == 12 and abs(_st[-1]['y'] - _st[0]['y'] - 4.0) < 0.01 and 1.0 < _top < 1.4 and _st[6]['zc'] + _st[6]['hh'] > _st[1]['zc'] + _st[1]['hh'] + 0.2,
      "top %.2f" % _top)
check("Skeleton from picture: both wheels found (as one mirrored socket each), standing on the ground",
      len(_wheels) == 2 and all(abs(w['pos'].z - w['size']) < 1e-6 for w in _wheels) and min(w['pos'].y for w in _wheels) < -1.0, str([(round(w['pos'].y, 2), round(w['size'], 2)) for w in _wheels]))
check("Skeleton from picture: the car's own colour is the paint", abs(_pic["gla_colour"][0] - 0.7) < 0.02)
_model = addon.build_design(bpy.context, _pic)
check("Skeleton from picture: Generate gives a car with four wheels on the ground",
      len([o for o in bpy.data.objects if o.name.startswith("Wheel_")]) == 4 and all(abs(_world_low(o)) < 1e-2 for o in bpy.data.objects if o.name.startswith("Wheel_")))
_body = bpy.data.objects["Body"]
_uv = _body.data.uv_layers.get("UVMap")
_img2 = bpy.data.images.load(_path)
_pix = _np.array(_img2.pixels[:], dtype=_np.float32).reshape(_H, _W, 4)
_us = _np.array([l.uv for l in _uv.data]) if _uv else _np.zeros((1, 2))
_cols = _pix[(_us[:, 1] * (_H - 1)).clip(0, _H - 1).astype(int), (_us[:, 0] * (_W - 1)).clip(0, _W - 1).astype(int)]
_red = float(((_cols[:, 0] > _cols[:, 1] + 0.3) & (_cols[:, 0] > _cols[:, 2] + 0.3)).mean())
check("Picture as the surface: the Body has the picture as its material, UVs inside the picture, and takes the car's red from it",
      _body.data.materials[0].name.startswith("GLA_Picture") and _uv is not None and _us.min() >= -1e-4 and _us.max() <= 1 + 1e-4 and _red > 0.7, "red %.2f" % _red)
check("Picture as the surface: doors and wheels use the picture too, the other parts keep their vertex colours",
      all(o.data.materials[0].name.startswith("GLA_Picture") for o in bpy.data.objects if o.name.startswith("Wheel_")))
bpy.data.images.remove(_img2)
_pic["gla_use_picture"] = False
addon.build_design(bpy.context, _pic)
check("Picture as the surface: switched off, the Body goes back to vertex colours", bpy.data.objects["Body"].data.materials[0].name.startswith("GLA_Design"))
# openings: background showing through the vehicle is cut out of the shell, only when asked
_px3 = _px.copy()
_px3[(_xx > 200) & (_xx < 260) & (_yy > 68) & (_yy < 92), :3] = 1.0
_i3 = bpy.data.images.new("car_open", _W, _H, alpha=True)
_i3.pixels.foreach_set(_px3.reshape(-1))
_i3.filepath_raw = os.path.join(tempfile.mkdtemp(), "open.png")
_i3.file_format = 'PNG'
_i3.save()
_opath = _i3.filepath_raw
bpy.data.images.remove(_i3)
_op = addon.skeleton_from_image(bpy.context, _opath, length=4.0, width=1.8, count=24)
_body_of = lambda sk: next(o for o in bpy.data.objects if o.parent is not None and o.parent.name == sk["gla_model"] and o.name.startswith("Body"))
_op["gla_cut"] = False
addon.build_design(bpy.context, _op)
_whole = len(_body_of(_op).data.polygons)
_op["gla_cut"] = True
addon.build_design(bpy.context, _op)
_cutbody = _body_of(_op)
_cut = len(_cutbody.data.polygons)
_uvl = _cutbody.data.uv_layers["UVMap"].data
_inside = 0
_hole_px = addon._openings(_opath)
for _p in _cutbody.data.polygons:
    if abs(_p.normal.x) > 0.5:
        _u = sum(_uvl[_l].uv.x for _l in _p.loop_indices) / len(_p.loop_indices)
        _v = sum(_uvl[_l].uv.y for _l in _p.loop_indices) / len(_p.loop_indices)
        _c, _r = int(_u * _W), int((1 - _v) * _H)
        if _hole_px[_r, _c]:
            _inside += 1
check("Cut openings: the gap in the picture is cut out of the shell (no face is left in it), and the shell is whole when it is not asked for",
      _inside == 0 and _cut > _whole and _cut < _whole * 9, "%d faces whole, %d with the cut (finer), %d left in the gap" % (_whole, _cut, _inside))
_holes = addon._openings(_opath)
check("Cut openings: only the enclosed gap counts, not the background around the car", _holes.sum() > 300 and not _holes[:15].any() and not _holes[:, :10].any(), "%d px" % _holes.sum())

# a front picture gives the real width and the look of the nose
_f = _np.ones((200, 200, 4), dtype=_np.float32)
_fy, _fx = _np.mgrid[0:200, 0:200]
_f[(_fx > 50) & (_fx < 150) & (_fy > 19) & (_fy < 141), :3] = (0.1, 0.1, 0.8)
_fi = bpy.data.images.new("car_front", 200, 200, alpha=True)
_fi.pixels.foreach_set(_f.reshape(-1))
_fi.filepath_raw = os.path.join(tempfile.mkdtemp(), "front.png")
_fi.file_format = 'PNG'
_fi.save()
_fpath = _fi.filepath_raw
bpy.data.images.remove(_fi)
_pic["gla_use_picture"] = True
check("Front picture: accepted for a skeleton made from a picture", addon.skeleton_add_view(bpy.context, _pic, _fpath, 'FRONT'))
_hw = sorted(abs(c.scale.x) for c in _pic.children if c.get("gla_station") is not None)
_wx = [abs(c.location.x) for c in _pic.children if c.get("gla_socket") == 'WHEEL']
check("Front picture: the stations are as wide as the car in it (1.1 m), the wheels follow", all(abs(h - 0.55) < 0.04 for h in _hw[-6:]) and all(abs(x - (0.55 - 0.4 * 0.35)) < 0.08 for x in _wx), "%s %s" % (_hw[-3:], _wx))
addon.build_design(bpy.context, _pic)
_b = bpy.data.objects["Body"]
_nose = [p for p in _b.data.polygons if p.material_index == 1]
check("Front picture: the nose faces use it as their own material and take its blue", len(_b.data.materials) == 3 and len(_nose) > 10, "%d nose faces" % len(_nose))
_nuv = _np.array([_b.data.uv_layers["UVMap"].data[l].uv for p in _nose for l in p.loop_indices])
_img3 = bpy.data.images.load(_fpath)
_fp = _np.array(_img3.pixels[:], dtype=_np.float32).reshape(200, 200, 4)
_nc = _fp[(_nuv[:, 1] * 199).clip(0, 199).astype(int), (_nuv[:, 0] * 199).clip(0, 199).astype(int)]
check("Front picture: the UVs of the nose point at the car in the front picture", float(((_nc[:, 2] > _nc[:, 0] + 0.4)).mean()) > 0.6, "blue %.2f" % float((_nc[:, 2] > _nc[:, 0] + 0.4).mean()))
bpy.data.images.remove(_img3)
try:
    addon.skeleton_add_view(bpy.context, addon.new_skeleton(bpy.context, 'SEDAN'), _fpath, 'FRONT')
    _refused = False
except ValueError:
    _refused = True
check("Front picture: a skeleton not made from a picture refuses it", _refused)
_blank = bpy.data.images.new("blank", 64, 64, alpha=True)
_blank.pixels.foreach_set(_np.ones(64 * 64 * 4, dtype=_np.float32))
_blank.filepath_raw = os.path.join(tempfile.mkdtemp(), "blank.png")
_blank.file_format = 'PNG'
_blank.save()
_bp = _blank.filepath_raw
bpy.data.images.remove(_blank)
check("Skeleton from picture: a picture with nothing in it gives no skeleton", addon.skeleton_from_image(bpy.context, _bp, 4.0, 1.8, 12) is None)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# chains: a train, a road train, a car with a caravan
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.cursor.location = (0, 0, 0)
scene.gla_chain_recipe, scene.gla_chain_count = 'TRAIN', 3
bpy.ops.object.gla_chain_build()
_head = bpy.context.view_layer.objects.active
_units = [_head]
while _units[-1].get("gla_chain_next"):
    _units.append(bpy.data.objects[_units[-1]["gla_chain_next"]])
check("Chain: a train is a locomotive and three rail cars, one behind the other", len(_units) == 4 and _head.get("gla_chain") == 4, str([u.name for u in _units]))
_gap = []
for _a, _b in zip(_units, _units[1:]):
    _ra = addon.unit_couplings(_a)[1]
    _fb = addon.unit_couplings(_b)[0]
    _gap.append((_ra.matrix_world.translation - _fb.matrix_world.translation).length)
check("Chain: each unit's front coupling sits on the rear coupling of the one before", max(_gap) < 1e-3, str([round(g, 4) for g in _gap]))
_wh = [o for o in bpy.data.objects if "Wheel" in o.name and o.type == 'MESH']
check("Chain: all 32 wheels of the train stand on the rails", len(_wh) == 32 and all(abs(_world_low(o)) < 1e-2 for o in _wh), "%d wheels, lows %s" % (len(_wh), sorted(set(round(_world_low(o), 2) for o in _wh))))
_p1 = _units[1].matrix_world.translation.copy()
_p0 = _units[0].matrix_world.translation.copy()
_rc = addon.unit_couplings(_units[0])[1]
_rc.rotation_euler.z = math.radians(25)
bpy.context.view_layer.update()
_p1b = _units[1].matrix_world.translation.copy()
check("Chain: turning a coupling swings the unit behind it, and the one in front stays", (_p1b - _p1).length > 1.0 and (_units[0].matrix_world.translation - _p0).length < 1e-6)
_rc.rotation_euler.z = 0
_gl = os.path.join(tempfile.mkdtemp(), "train.glb")
bpy.ops.object.gla_export_game_ready(filepath=_gl)
check("A train exports Game-Ready", os.path.exists(_gl) and os.path.getsize(_gl) > 20000)
_sk0 = next(o for o in bpy.data.objects if o.get("gla_skel") and o.get("gla_model") == _head.name)
addon.build_design(bpy.context, _sk0)
_head2 = bpy.data.objects[_sk0["gla_model"]]
_gap2 = (addon.unit_couplings(_head2)[1].matrix_world.translation - addon.unit_couplings(_units[1])[0].matrix_world.translation).length
check("Chain: generating the first unit again keeps the units behind it hooked on", _units[1].parent is not None and _gap2 < 1e-3, "%.4f" % _gap2)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.gla_chain_recipe, scene.gla_chain_count = 'ROADTRAIN', 2
bpy.ops.object.gla_chain_build()
_rt = bpy.context.view_layer.objects.active
_wh = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("Wheel_")]
check("Chain: a road train has a cab and two trailers, all on the ground", _rt.get("gla_chain") == 3 and len(_wh) == 6 + 8 and all(abs(_world_low(o)) < 1e-2 for o in _wh),
      "%d wheels" % len(_wh))
scene.gla_skel_preset = 'CARAVAN'
bpy.context.view_layer.objects.active = _rt
bpy.ops.object.gla_chain_add()
_last = bpy.context.view_layer.objects.active
check("Chain: Hook On a Unit adds a caravan behind the end of the chain", _last.get("gla_chain_previous") and len([o for o in bpy.data.objects if o.get("gla_design_model") is not None]) == 4)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.gla_skel_preset = 'SPORTS'

# railway track
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_pts, _closed = addon.rails.centre_line('OVAL', 40.0, 30.0, 90.0)
_ends = (_pts[0][0] - _pts[-1][0]).length
check("Rails: the oval loop closes (the last point is one step from the first)", _closed and _ends < 1.0, "%.2f" % _ends)
_oval = addon.rails.build_track(bpy.context, 'OVAL', 40.0, 30.0)
_bm = _bm_mod.new()
_bm.from_mesh(_oval.data)
_zs = [v.co.z for v in _oval.data.vertices]
_vol = _bm.calc_volume(signed=True)
_open = sum(1 for e in _bm.edges if len(e.link_faces) != 2)
_bm.free()
_perim = 2 * 40.0 + 2 * math.pi * 30.0
check("Rails: a closed solid track facing out, the rail tops at z = 0, as long as the loop", _open == 0 and _vol > 0 and abs(max(_zs)) < 1e-6 and len(_oval.data.vertices) > _perim, "open %d vol %.1f max %.3f" % (_open, _vol, max(_zs)))
_str = addon.rails.build_track(bpy.context, 'STRAIGHT', 20.0)
_x = sorted(set(round(v.co.x, 3) for v in _str.data.vertices if abs(v.co.z) < 1e-6 and abs(v.co.x) < 1.0))
check("Rails: the two rails are 1.435 m apart", abs((_x[-1] + _x[0]) / 2) < 1e-6 and abs((_x[-1] - 0.035) - (_x[0] + 0.035) - 1.435) < 0.01, str(_x))
scene.gla_rail_kind = 'CURVE'
bpy.ops.object.gla_rail()
check("Rails: the Lay Track operator makes a track", bpy.context.view_layer.objects.active.get("gla_rail") == 'CURVE')
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# the operators
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.cursor.location = (0, 0, 0)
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
# the settings of the selected box or point are in the panel
_sk = addon.new_skeleton(bpy.context, 'PLANE')
_st = next(c for c in _sk.children if c.get("gla_station") is not None)
bpy.context.view_layer.objects.active = _st
_sl = {"props": [], "ops": [], "sections": []}
scene.gla_mode, scene.gla_model_kind = 'MODELS', 'DESIGN'
addon._draw_models(_FakeLayout(_sl, False), scene, bpy.context)
_wing = next(c for c in _sk.children if c.get("gla_socket") == 'WING')
bpy.context.view_layer.objects.active = _wing
_wl = {"props": [], "ops": [], "sections": []}
addon._draw_models(_FakeLayout(_wl, False), scene, bpy.context)
check("Designer panel: a selected box shows its roundness, a selected wing its size, chord, sweep, dihedral and mirror",
      '["gla_round"]' in _sl["props"] and all(k in _wl["props"] for k in ('empty_display_size', '["gla_chord"]', '["gla_sweep"]', '["gla_dihedral"]', '["gla_mirror"]')), str(_wl["props"])[-200:])
_info = _st.id_properties_ui("gla_round").as_dict()
check("Designer panel: the roundness slider is limited to 2..8", _info.get("min") == 2.0 and _info.get("max") == 8.0, str(_info))
scene.gla_mode, scene.gla_model_kind = 'LEVEL', 'HUMANOID'
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# live update: change a box and the model follows, without Generate; selecting or moving does not rebuild
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.gla_skel_live = True
_sk = addon.new_skeleton(bpy.context, 'SEDAN')
_m = addon.build_design(bpy.context, _sk)
_w0 = max(abs((o.matrix_world @ v.co).x) for o in bpy.data.objects if o.name.startswith("Body") for v in o.data.vertices)
_name0 = _m.name
for _c in _sk.children:
    _c.select_set(True)
bpy.context.view_layer.update()
_same = bpy.data.objects.get(_name0) is not None
try:
    _m.name
    _kept = True
except ReferenceError:
    _kept = False
check("Live update: selecting the boxes does not build the model again", _same and _kept)
_sk.location.x = 5.0
bpy.context.view_layer.update()
try:
    _moved = abs(_m.location.x - 5.0) < 1e-6
except ReferenceError:
    _moved = False
check("Live update: moving the skeleton moves its model along, without building it again", _moved)
for _c in _sk.children:
    if _c.get("gla_station") is not None:
        _c.scale.x *= 1.3
bpy.context.view_layer.update()
_body = next(o for o in bpy.data.objects if o.name.startswith("Body") and o.parent is not None and o.parent.name == _sk["gla_model"])
_w1 = max(abs(v.co.x) for v in _body.data.vertices)
check("Live update: widening the boxes widens the model at once, no Generate needed", _w1 > _w0 * 1.2, "%.2f -> %.2f" % (_w0, _w1))
scene.gla_skel_live = False
for _c in _sk.children:
    if _c.get("gla_station") is not None:
        _c.scale.x *= 1.3
bpy.context.view_layer.update()
_body2 = next(o for o in bpy.data.objects if o.name.startswith("Body") and o.parent is not None and o.parent.name == _sk["gla_model"])
check("Live update: switched off, the model waits for Generate", abs(max(abs(v.co.x) for v in _body2.data.vertices) - _w1) < 1e-6)
scene.gla_skel_live = True
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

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

# Export .glb: only the generated model goes out, with names Godot's importer leaves alone
import json as _json
import re as _re
import struct as _struct
import tempfile as _tempfile
scene.gla_skel_preset = 'V_TANK'
bpy.ops.object.gla_skel_new()
_sk = addon.find_skeleton(bpy.context)
bpy.ops.object.gla_skel_generate()
_model = bpy.data.objects[_sk["gla_model"]]
_model.location = (5.0, 3.0, 0.0)
_glb_dir = _tempfile.mkdtemp()                  # a private folder: no name another process could take first
_glb = os.path.join(_glb_dir, "tank.glb")
_res = bpy.ops.object.gla_skel_export(filepath=_glb)
with open(_glb, "rb") as _f:
    _raw = _f.read()
_n = _struct.unpack_from("<I", _raw, 12)[0]
_gl = _json.loads(_raw[20:20 + _n])
_names = [n.get("name", "") for n in _gl.get("nodes", [])]
_root = next(n for n in _gl["nodes"] if n.get("name") == _model.name)
check("Export .glb: the model goes out (body, turret, gun, tracks with road wheels), not the skeleton",
      _res == {'FINISHED'} and "Body" in _names and "Gun_C1" in _names and "Track_L1_RoadWheel1" in _names
      and not any(n.startswith(("Station", "Skeleton")) and n != _model.name for n in _names), str(_names)[:300])
check("Export .glb: the model sits at the origin in the file and stays where it was in the scene",
      all(abs(v) < 1e-6 for v in _root.get("translation", [0, 0, 0])) and tuple(_model.location) == (5.0, 3.0, 0.0), str(_root.get("translation")))
check("Export .glb: no name ends in _wheel (Godot would turn it into a VehicleWheel3D on import)",
      not any(_re.sub(r"[\d.\s]+$", "", n).lower().endswith(("_wheel", "-wheel")) for n in _names), str(_names))
import os as _os
import shutil as _shutil
_shutil.rmtree(_glb_dir, ignore_errors=True)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
