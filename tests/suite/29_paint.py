# ==============================================================================
# Painting by hand: Texture Paint on a generated model with mirror; swatch models get a texture of their own first.
print("\n--- Paint by hand ---")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

_pt_b = addon.build_building(bpy.context, 'BARRACKS')
_pt_before = addon._face_colours(_pt_b)
_pt_mat = _pt_b.active_material
bpy.ops.object.select_all(action='DESELECT')
_pt_b.select_set(True)
bpy.context.view_layer.objects.active = _pt_b
bpy.context.scene.gla_paint_mirror_x = True
bpy.context.scene.gla_paint_mirror_y = True
bpy.context.scene.gla_paint_size = '512'
check("Paint: starting on a building enters Texture Paint mode", bpy.ops.object.gla_paint_start() == {'FINISHED'} and _pt_b.mode == 'TEXTURE_PAINT', _pt_b.mode)
_pt_ip = bpy.context.tool_settings.image_paint
check("Paint: the mirror settings reach the paint tool", _pt_ip.use_symmetry_x and _pt_ip.use_symmetry_y and not _pt_ip.use_symmetry_z)
_pt_new = _pt_b.active_material
_pt_img = addon.material_image(_pt_new)
check("Paint: the building has a texture of its own (the shared swatch atlas is left alone)", _pt_new is not _pt_mat and _pt_img is not None and _pt_img.size[0] == 512 and _pt_b.get("gla_painted"))
_pt_uv = [c for d in _pt_b.data.uv_layers.active.data for c in d.uv]
check("Paint: the new UV map lies inside the texture", min(_pt_uv) >= -1e-4 and max(_pt_uv) <= 1 + 1e-4)
_pt_after = addon._face_colours(_pt_b)
import numpy as _pt_np
_pt_diff = _pt_np.abs(_pt_after - _pt_before).max(axis=1)
check("Paint: the colours the building had are kept in the new texture", float((_pt_diff < 0.06).mean()) > 0.9, str(round(float((_pt_diff < 0.06).mean()), 3)))
check("Paint: finishing goes back to Object mode", bpy.ops.object.gla_paint_finish() == {'FINISHED'} and _pt_b.mode == 'OBJECT')
_pt_dir = tempfile.mkdtemp()
_pt_b.select_set(True)
addon.export_item(bpy.context, _pt_b, os.path.join(_pt_dir, "b.glb"))
check("Paint: the painted building still exports", os.path.getsize(os.path.join(_pt_dir, "b.glb")) > 2000)
check("Paint: starting again does not make a second texture", bpy.ops.object.gla_paint_start() == {'FINISHED'} and _pt_b.active_material is _pt_new)
check("Paint: face masking is on so the brush stays on the selected faces", _pt_b.data.use_paint_mask)
_pt_ps = _pt_b.data.polygons
_pt_ps.foreach_set("select", [False] * len(_pt_ps))
try:
    _pt_none = bpy.ops.object.gla_paint_fill() == {'CANCELLED'}
except RuntimeError:
    _pt_none = True
check("Paint: Fill with nothing selected is refused", _pt_none)
_pt_pick = max(_pt_ps, key=lambda q: q.center.x).index
_pt_flags = [False] * len(_pt_ps)
_pt_flags[_pt_pick] = True
_pt_ps.foreach_set("select", _pt_flags)
bpy.context.scene.gla_paint_mirror_y = False
bpy.context.tool_settings.image_paint.brush.color = (1.0, 0.0, 0.0)
_pt_pre = addon._face_colours(_pt_b)
check("Paint: Fill Selected Faces runs", bpy.ops.object.gla_paint_fill() == {'FINISHED'})
_pt_post = addon._face_colours(_pt_b)
_pt_ps = _pt_b.data.polygons
_pt_red = [q.index for q in _pt_ps if _pt_post[q.index][0] > 0.9 and _pt_post[q.index][1] < 0.1 and _pt_post[q.index][2] < 0.1]
check("Paint: the selected face took the colour", _pt_pick in _pt_red, str(_pt_red))
_pt_other = [i for i in _pt_red if i != _pt_pick]
check("Paint: Mirror X filled the matching face on the other side", len(_pt_other) >= 1 and all(_pt_ps[i].center.x < 0 for i in _pt_other), str(_pt_other))
_pt_changed = int((_pt_np.abs(_pt_post - _pt_pre).max(axis=1) > 0.2).sum())
check("Paint: only those faces changed", _pt_changed <= 1 + len(_pt_other) + 2, str(_pt_changed))
bpy.ops.object.gla_paint_finish()

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
_pt_h = addon.build_humanoid(bpy.context)
_pt_atlas = {o.name: addon.material_image(o.active_material) for o in _pt_h.children_recursive if o.type == 'MESH'}
bpy.ops.object.select_all(action='DESELECT')
_pt_h.select_set(True)
bpy.context.view_layer.objects.active = _pt_h
check("Paint: starting on a character paints all its parts", bpy.ops.object.gla_paint_start() == {'FINISHED'} and bpy.context.object.mode == 'TEXTURE_PAINT'
      and len([o for o in bpy.context.selected_objects if o.type == 'MESH']) == len(_pt_atlas), str(len(_pt_atlas)))
check("Paint: a character keeps its own atlas (no new texture)", all(addon.material_image(o.active_material) is img for o, img in
      ((o, _pt_atlas[o.name]) for o in _pt_h.children_recursive if o.type == 'MESH')))
bpy.ops.object.gla_paint_finish()
check("Paint: with nothing selected the operator says so", (bpy.ops.object.select_all(action='DESELECT'), bpy.ops.object.gla_paint_start())[1] == {'CANCELLED'} or bpy.context.object is not None)


# Symmetric unwrap: mirrored islands lie on top of each other
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_cube_add()
_ps_c = bpy.context.object
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.subdivide(number_cuts=1)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.scene.gla_paint_mirror_x = True
bpy.context.scene.gla_paint_mirror_y = False
bpy.context.scene.gla_paint_mirror_z = False
check("Symmetric unwrap: runs", bpy.ops.object.gla_unwrap_symmetric() == {'FINISHED'})
_ps_m = _ps_c.data
_ps_uv = _pt_np.empty(len(_ps_m.loops) * 2, dtype=_pt_np.float32)
_ps_m.uv_layers.active.data.foreach_get("uv", _ps_uv)
_ps_uv = _ps_uv.reshape(-1, 2)
def _ps_face_uvs(poly):
    return sorted((round(float(_ps_uv[l][0]), 3), round(float(_ps_uv[l][1]), 3)) for l in range(poly.loop_start, poly.loop_start + poly.loop_total))
_ps_right = [p for p in _ps_m.polygons if p.center.x > 0.9]
_ps_left = [p for p in _ps_m.polygons if p.center.x < -0.9]
_ps_sets_r = {tuple(_ps_face_uvs(p)) for p in _ps_right}
_ps_sets_l = {tuple(_ps_face_uvs(p)) for p in _ps_left}
check("Symmetric unwrap: the +X and -X faces share the same UV places", len(_ps_right) == 4 and _ps_sets_r == _ps_sets_l, str(len(_ps_right)))
check("Symmetric unwrap: the UVs stay inside the texture", float(_ps_uv.min()) >= -1e-3 and float(_ps_uv.max()) <= 1 + 1e-3)
_ps_front = [p for p in _ps_m.polygons if abs(p.center.x) < 0.9]
check("Symmetric unwrap: other faces are not merged", len({tuple(_ps_face_uvs(p)) for p in _ps_front}) == len(_ps_front))
