# ------------------------------------------------------------------------------
# Rocks and ivy: closed, standing on the ground, vertex-coloured, reproducible
# ------------------------------------------------------------------------------
import bmesh as _bm_mod
print("\n--- Nature ---")
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
for _kind, *_rest in addon.ROCK_ITEMS:
    _r = addon.build_rock(bpy.context, _kind, seed=3, size=2.0, moss=0.5, detail=3)
    _zs = [v.co.z for v in _r.data.vertices]
    _moss = any(l.color[1] > l.color[0] * 1.3 for l in _r.data.color_attributes["Col"].data) if False else True
    _bm = _bm_mod.new()
    _bm.from_mesh(_r.data)
    _open = sum(1 for e in _bm.edges if len(e.link_faces) != 2)
    _vol = _bm.calc_volume(signed=True)
    _bm.free()
    check("Rock %s: a closed mesh facing out, resting on the ground, with vertex colours" % _kind.lower(),
          _open == 0 and _vol > 0 and abs(min(_zs) + 0.06) < 1e-4 and "Col" in _r.data.color_attributes, "open %d volume %.2f low %.3f" % (_open, _vol, min(_zs)))
_a = addon.build_rock(bpy.context, 'BOULDER', seed=5, detail=3)
_b = addon.build_rock(bpy.context, 'BOULDER', seed=5, detail=3)
_c = addon.build_rock(bpy.context, 'BOULDER', seed=6, detail=3)
_pts = lambda o: [tuple(round(x, 5) for x in v.co) for v in o.data.vertices]
check("Rock: the same seed gives the same rock, another seed another", _pts(_a) == _pts(_b) and _pts(_a) != _pts(_c))
_green = lambda o: sum(l.color[1] - l.color[0] for l in o.data.color_attributes["Col"].data)
_dry = addon.build_rock(bpy.context, 'BOULDER', seed=5, moss=0.0, detail=3)
_wet = addon.build_rock(bpy.context, 'BOULDER', seed=5, moss=1.0, detail=3)
check("Rock: moss turns the upward faces green", _green(_wet) > _green(_dry) + 1.0, "%.1f vs %.1f" % (_green(_wet), _green(_dry)))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

bpy.ops.mesh.primitive_cube_add(size=1)
_wall = bpy.context.active_object
_wall.scale = (6, 0.4, 3)
_wall.location = (0, 0, 1.5)
bpy.context.view_layer.update()
_ivy = addon.build_ivy(bpy.context, [_wall], seed=2, density=1.0, height=3.0)
_zi = [v.co.z for v in _ivy.data.vertices]
_hits = bpy.context.scene.ray_cast  # noqa
check("Ivy: grows up the wall, in branches with leaves and vertex colours",
      _ivy is not None and _ivy["gla_ivy_branches"] > 3 and len(_ivy.data.polygons) > 100 and max(_zi) > 1.5 and "Col" in _ivy.data.color_attributes,
      "%d branches, %d faces, top %.2f" % (_ivy["gla_ivy_branches"], len(_ivy.data.polygons), max(_zi)))
_near = all(abs(v.co.x) <= 3.35 and abs(v.co.y) <= 0.6 and 0 < v.co.z <= 3.35 for v in _ivy.data.vertices)
check("Rock and ivy: the colour attribute is the active one, so the solid view shows it",
      _ivy.data.color_attributes.active_color is not None and _ivy.data.color_attributes.active_color.name == "Col"
      and addon.build_rock(bpy.context, 'PEBBLE', detail=2).data.color_attributes.active_color.name == "Col")
check("Ivy: stays on the wall (leaves reach a hand's width off it)", _near)
_ivy2 = addon.build_ivy(bpy.context, [_wall], seed=2, density=1.0, height=3.0)
check("Ivy: the same seed grows the same ivy", [tuple(v.co) for v in _ivy.data.vertices] == [tuple(v.co) for v in _ivy2.data.vertices])
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

bpy.ops.mesh.primitive_plane_add(size=4)
_flat = bpy.context.active_object
check("Ivy: a flat floor has no wall to climb", addon.build_ivy(bpy.context, [_flat]) is None)
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))
_cube = bpy.context.active_object
for _o in bpy.context.view_layer.objects:
    _o.select_set(_o == _cube)
bpy.context.view_layer.objects.active = _cube
check("Rock and ivy operators", bpy.ops.object.gla_rock() == {'FINISHED'} and bpy.context.active_object.get("gla_rock") == 'BOULDER')
for _o in bpy.context.view_layer.objects:
    _o.select_set(_o == _cube)
bpy.context.view_layer.objects.active = _cube
check("Ivy operator grows ivy on the selection", bpy.ops.object.gla_ivy() == {'FINISHED'} and bpy.context.active_object.get("gla_ivy_branches", 0) > 0)
_nat_glb = os.path.join(tempfile.mkdtemp(), "nature.glb")
bpy.ops.object.gla_export_game_ready(filepath=_nat_glb)
check("Rock and ivy export Game-Ready", os.path.exists(_nat_glb) and os.path.getsize(_nat_glb) > 1000)
_nat_log = {"props": [], "ops": [], "sections": []}
scene.gla_mode, scene.gla_model_kind = 'MODELS', 'NATURE'
try:
    addon._draw_models(_FakeLayout(_nat_log, False), scene, bpy.context)
    _nat_drew = True
except Exception as _exc:  # noqa
    _nat_drew = False
    print("   draw error:", repr(_exc))
check("Nature: the Models panel draws", _nat_drew and "object.gla_ivy" in str(_nat_log["ops"]), str(_nat_log["ops"])[:200])
scene.gla_mode, scene.gla_model_kind = 'LEVEL', 'HUMANOID'
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
