# ------------------------------------------------------------------------------
# Floor Unevenness: soft bumps in the Blueprint's floor, only upwards, nothing changed at 0
# ------------------------------------------------------------------------------
print("\n--- Floor unevenness ---")
_fu_keep = (scene.wfc_width, scene.wfc_length, scene.wfc_height, scene.wfc_random_seed, scene.wfc_seed, scene.wfc_floor_unevenness,
            scene.wfc_floor_thickness)
scene.wfc_width, scene.wfc_length, scene.wfc_height = 12, 12, 1
scene.wfc_random_seed, scene.wfc_seed, scene.wfc_floor_thickness = False, 11, 0.0


def _fu_floor(amount):
    for _o in list(bpy.data.objects):
        bpy.data.objects.remove(_o, do_unlink=True)
    scene.wfc_floor_unevenness = amount
    bpy.ops.object.generate_game_blueprint()
    _bp = bpy.data.objects[addon.BLUEPRINT_OBJECT_NAME]
    _ev = _bp.evaluated_get(bpy.context.evaluated_depsgraph_get())
    _m = _ev.to_mesh()
    _zs = [v.co.z for v in _m.vertices if -0.1 < v.co.z < 0.5]
    _top = [v.co.z for v in _m.vertices if -0.001 <= v.co.z < 0.5]
    _c = _m.copy()
    _valid = not _c.validate(verbose=False, clean_customdata=False)
    bpy.data.meshes.remove(_c)
    _smooth = sum(1 for p in _m.polygons if p.use_smooth)
    _loose = sum(1 for e in _m.edges if len([p for p in _m.polygons if e.key in p.edge_keys]) == 0) if len(_m.edges) < 20000 else 0
    _res = (len(_m.vertices), min(_zs), max(_zs), _valid, _smooth, len(_m.polygons))
    _ev.to_mesh_clear()
    return _res


_flat = _fu_floor(0.0)
check("Floor unevenness: at 0 the floor is flat, plain cubes, flat shaded (as before)", _flat[2] <= 1e-6 and _flat[3] and _flat[4] == 0, str(_flat))
_bumpy = _fu_floor(0.08)
check("Floor unevenness: 0.08 m raises the floor in bumps up to 0.08 m, never below its flat height", _bumpy[3]
      and 0.03 < _bumpy[2] <= 0.0801 and abs(_bumpy[1] - _flat[1]) < 1e-6 and _bumpy[0] > _flat[0], str(_bumpy))
check("Floor unevenness: the bumpy tops shade smooth", _bumpy[4] > 0, str(_bumpy[4]))
scene.wfc_width, scene.wfc_length, scene.wfc_height, scene.wfc_random_seed, scene.wfc_seed, scene.wfc_floor_unevenness, \
    scene.wfc_floor_thickness = _fu_keep
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
