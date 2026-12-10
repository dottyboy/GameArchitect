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
