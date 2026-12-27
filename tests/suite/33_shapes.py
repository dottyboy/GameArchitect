# ------------------------------------------------------------------------------
# Shape modelling: add, cut, intersect, soft blend, live update, bake
# ------------------------------------------------------------------------------
import bmesh as _bm_mod
print("\n--- Shapes ---")
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)


def _sh_volume(obj):
    bm = _bm_mod.new()
    bm.from_mesh(obj.data)
    result = (bm.calc_volume(signed=True), sum(1 for e in bm.edges if len(e.link_faces) != 2))
    bm.free()
    return result


def _sh_new(kind, **kw):
    m = addon.new_model(bpy.context, (0, 0, 0))
    m.gla_shape_res = 64
    s = addon.add_shape(bpy.context, m, kind, location=(0, 0, 0), **kw)
    addon.rebuild(m, force=True)
    return m, s


_sh_exact = {'BOX': 8.0, 'SPHERE': 4.18879, 'CYLINDER': 6.28319, 'CONE': 2.0944, 'TORUS': 1.2337}
for _kind, _want in _sh_exact.items():
    _m, _s = _sh_new(_kind)
    _v, _open = _sh_volume(_m)
    check("Shapes: %s is a closed mesh of the right volume, facing out" % _kind.lower(),
          abs(_v - _want) < 0.08 * _want and _open == 0, "volume %.3f want %.3f, open edges %d" % (_v, _want, _open))
    bpy.data.objects.remove(_s)
    bpy.data.objects.remove(_m)

_m, _a = _sh_new('BOX')
_b = addon.add_shape(bpy.context, _m, 'BOX', location=(1, 0, 0))
addon.rebuild(_m)
_union = _sh_volume(_m)[0]
_b.gla_shape_op = 'SUBTRACT'
addon.rebuild(_m)
_cut = _sh_volume(_m)[0]
_b.gla_shape_op = 'INTERSECT'
addon.rebuild(_m)
_both = _sh_volume(_m)[0]
check("Shapes: add, cut and intersect two boxes", abs(_union - 12) < 0.6 and abs(_cut - 4) < 0.3 and abs(_both - 4) < 0.3,
      "%.2f %.2f %.2f" % (_union, _cut, _both))
_b.gla_shape_op = 'ADD'
_b.location = (1.5, 1.5, 0)
bpy.context.view_layer.update()
check("Shapes: moving a shape rebuilds the model by itself", abs(max(v.co.x for v in _m.data.vertices) - 2.5) < 0.1,
      "max x %.2f" % max(v.co.x for v in _m.data.vertices))
addon.rebuild(_m)
_hard = _sh_volume(_m)[0]
_b.gla_shape_blend = 0.6
addon.rebuild(_m)
check("Shapes: blend fills the joint", _sh_volume(_m)[0] > _hard + 0.05, "%.3f -> %.3f" % (_hard, _sh_volume(_m)[0]))
_before = [tuple(v.co) for v in _m.data.vertices]
_m.location = (5, 0, 0)
bpy.context.view_layer.update()
check("Shapes: moving the model leaves its mesh alone", _before == [tuple(v.co) for v in _m.data.vertices])

bpy.context.view_layer.objects.active = _b
bpy.ops.object.gla_shape_edit(name=_b.name, action='UP')
check("Shapes: a shape can be moved up the list", addon.shape_objects(_m) == [_b, _a])
bpy.context.scene.gla_shape_bake_res = 96
bpy.ops.object.gla_shape_bake()
_bk = bpy.context.view_layer.objects.active
check("Shapes: bake makes a finer plain mesh and hides the sources",
      _bk.name.startswith("ShapeBake") and not _bk.gla_shape_model and len(_bk.data.polygons) > len(_m.data.polygons)
      and not _m.visible_get() and not _a.visible_get() and tuple(_bk.matrix_world.translation) == (5, 0, 0))
_sh_glb = os.path.join(tempfile.mkdtemp(), "shape.glb")
bpy.ops.object.gla_export_game_ready(filepath=_sh_glb)
check("Shapes: the baked mesh exports Game-Ready", os.path.exists(_sh_glb) and os.path.getsize(_sh_glb) > 1000)

bpy.ops.object.gla_shape_new()
_n = bpy.context.view_layer.objects.active
bpy.ops.object.gla_shape_add(kind='TORUS')
_t = bpy.context.view_layer.objects.active
_t.gla_shape_tube = 0.5
check("Shapes: the buttons add a model and shapes to it", _n.gla_shape_model and _t.parent == _n and len(addon.shape_objects(_n)) == 2
      and len(_n.data.polygons) > 0)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

_sh_log = {"props": [], "ops": [], "sections": []}
scene.gla_mode, scene.gla_model_kind = 'MODELS', 'SHAPE'
bpy.ops.object.gla_shape_new()
try:
    addon._draw_models(_FakeLayout(_sh_log, False), scene, bpy.context)
    _sh_drew = True
except Exception as _exc:  # noqa
    _sh_drew = False
    print("   draw error:", repr(_exc))
check("Shapes: the Models panel draws the shape list", _sh_drew and "object.gla_shape_bake" in str(_sh_log["ops"]), str(_sh_log["ops"])[:300])
scene.gla_mode, scene.gla_model_kind = 'LEVEL', 'HUMANOID'
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)

# the live handler only looks at what changed
_m, _a = _sh_new('BOX')
_b = addon.add_shape(bpy.context, _m, 'BOX', location=(3, 0, 0))
addon.rebuild(_m)
_calls = []
_orig_rebuild = addon.shapes.rebuild
addon.shapes.rebuild = lambda model, force=False: (_calls.append(model.name), _orig_rebuild(model, force))[1]
_crowd = [bpy.data.objects.new("Crowd%d" % i, None) for i in range(2000)]
for _c in _crowd:
    bpy.context.collection.objects.link(_c)
bpy.context.view_layer.update()
_calls.clear()
_crowd[0].location = (9, 9, 9)
bpy.context.view_layer.update()
check("Shapes: moving an unrelated object rebuilds no model", _m.name not in _calls, str(_calls))
_b.location = (4, 0, 0)
bpy.context.view_layer.update()
check("Shapes: moving a shape rebuilds only its model", _calls == [_m.name], str(_calls))
bpy.data.objects.remove(_b, do_unlink=True)
bpy.context.view_layer.update()
check("Shapes: deleting a shape updates the model", max(v.co.x for v in _m.data.vertices) < 1.5,
      "max x %.2f" % max(v.co.x for v in _m.data.vertices))
addon.shapes.rebuild = _orig_rebuild
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
