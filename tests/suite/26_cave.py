# ==============================================================================
# Caves: cellular-automaton map, joined chambers, and the crossing check.
print("\n--- Caves ---")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
_cv_bad = []
for _size in (24, 48):
    for _den in (0.40, 0.46, 0.52):
        for _seed in (1, 2, 3):
            _cv = addon.build_cave(_size, _den, 0.8, _seed)
            if not addon.cave_reachable(_cv) or len(_cv["cells"]) < _size * _size * 0.05:
                _cv_bad.append((_size, _den, _seed, len(_cv["cells"])))
check("Cave: every setting gives a cave that can be walked from start to goal", not _cv_bad, str(_cv_bad))
_cv = addon.build_cave(48, 0.46, 0.5, 4)
_cells = _cv["cells"]
_reach = addon.cave._bfs(_cells, _cv["start"])
check("Cave: all open cells are joined into one chamber system", len(_reach) == len(_cells) and all(_cv["open"][i][j] for i, j in _cells))
check("Cave: start and goal are far apart", _reach[_cv["goal"]] > 30, str(_reach[_cv["goal"]]))
_cv2 = addon.build_cave(48, 0.46, 0.5, 4)
check("Cave: the same seed gives the same cave", _cv["open"] == _cv2["open"] and _cv["floor"] == _cv2["floor"] and _cv["open"] != addon.build_cave(48, 0.46, 0.5, 5)["open"])
_low = addon.build_cave(48, 0.46, 0.5, 4)
for _row in _low["ceil"]:
    for _k in range(len(_row)):
        _row[_k] = -50.0
check("Cave: the check refuses a ceiling that is too low", not addon.cave_reachable(_low))
_steep = addon.build_cave(48, 0.46, 0.5, 4)
for _cell, _dist in addon.cave._bfs(_steep["cells"], _steep["start"]).items():
    if _dist >= 10:                      # a cliff all round the start: the goal lies beyond it
        for _a in (0, 1):
            for _b in (0, 1):
                _steep["floor"][_cell[0] + _a][_cell[1] + _b] = 6.0
                _steep["ceil"][_cell[0] + _a][_cell[1] + _b] = 12.0
check("Cave: the check refuses a floor that is too steep", not addon.cave_reachable(_steep))
_cut = addon.build_cave(48, 0.46, 0.5, 4)
_col = (_cut["start"][0] + _cut["goal"][0]) // 2
_split = abs(_cut["start"][0] - _cut["goal"][0]) > 2          # a whole column of cells removed between them cuts the cave in two
check("Cave: the check refuses a cave cut in two", _split and addon.cave_reachable(_cut) and not addon.cave_reachable(dict(_cut, cells={c for c in _cut["cells"] if c[0] != _col})))
_obj = addon.build_cave_object(bpy.context, 32, 0.46, 0.5, 3, location=(10, 0, 0))
_info = json.loads(_obj["gla_cave"])
_names = sorted(c.name for c in _obj.children)
_pol = _obj.data.polygons
check("Cave: object with three materials, closed walls and start/goal markers", _names == ["GLA_Goal", "GLA_Start"] and len(_obj.data.materials) == 3
      and len(_pol) > 500 and _info["crossable"] and abs(_obj.matrix_world.translation.x - 10) < 1e-6, "%s %s" % (_names, _info["crossable"]))
_ups = sum(1 for p in _pol if p.material_index == 0 and p.normal.z > 0.3)
_downs = sum(1 for p in _pol if p.material_index == 2 and p.normal.z < -0.3)
check("Cave: floor faces up and ceiling faces down", _ups > 100 and _ups == sum(1 for p in _pol if p.material_index == 0) and _downs == sum(1 for p in _pol if p.material_index == 2))
_obj = addon.build_cave_object(bpy.context, 24, 0.46, 0.5, 9)
check("Cave: a new cave replaces the old one", len([o for o in bpy.data.objects if o.name.startswith(addon.CAVE_OBJECT_NAME)]) == 1)
bpy.context.scene.gla_cave_size = 28
check("Cave: operator builds from the panel settings", bpy.ops.object.gla_cave() == {'FINISHED'}
      and json.loads(bpy.data.objects[addon.CAVE_OBJECT_NAME]["gla_cave"])["size"] == 28)
