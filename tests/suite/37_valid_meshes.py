# ------------------------------------------------------------------------------
# Generated meshes are valid (what the glTF exporter calls "may be exported wrongly" when they are not)
# ------------------------------------------------------------------------------
print("\n--- Valid meshes ---")


def _is_valid(mesh):
    c = mesh.copy()
    changed = c.validate(verbose=False, clean_customdata=False)
    bpy.data.meshes.remove(c)
    return not changed


for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
bpy.ops.object.generate_level_tower()
_tw = bpy.data.objects.get(addon.TOWER_OBJECT_NAME)
check("Valid meshes: the tower (its spiral stair meets at the axis: triangles, not quads with a repeated corner)", _tw is not None and _is_valid(_tw.data))
for _name, _fn in (("grass", addon.terrain._build_grass_mesh), ("flower", addon.terrain._build_flower_mesh)):
    _m = _fn(7).to_mesh("probe_" + _name)
    check("Valid meshes: a %s tuft, two-sided, with a back face on vertices of its own" % _name, _is_valid(_m) and len(_m.polygons) >= 10)
    bpy.data.meshes.remove(_m)
_soup = addon._TowerMesh()
_quad = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
_uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
_soup.poly('a', _quad, _uv, (0, 0, 1), 0)
_soup.poly('a', _quad, _uv, (0, 0, 1), 1)
_soup.poly('a', [(2, 0, 0), (3, 0, 0), (3, 0, 0), (2, 1, 0)], _uv, (0, 0, 1), 0)
_m = _soup.to_mesh("probe_soup")
check("Valid meshes: a face repeated on the same corners gets corners of its own; a corner given twice makes a triangle",
      _is_valid(_m) and len(_m.polygons) == 3 and sorted(len(p.vertices) for p in _m.polygons) == [3, 4, 4])
bpy.data.meshes.remove(_m)
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
