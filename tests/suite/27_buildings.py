# ==============================================================================
# Buildings: footprints of whole cells, painted from one atlas, a turning gun tower.
print("\n--- Buildings ---")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
_bd_bad = []
for _kind, _label, _text, (_cw, _cd) in addon.BUILDING_ITEMS:
    _o = addon.build_building(bpy.context, _kind)
    _xs = [v.co.x for v in _o.data.vertices]
    _ys = [v.co.y for v in _o.data.vertices]
    _zs = [v.co.z for v in _o.data.vertices]
    _w, _d = _cw * addon.BUILDING_CELL, _cd * addon.BUILDING_CELL
    _fit = max(_xs) - min(_xs) <= _w + 0.01 and max(_ys) - min(_ys) <= _d + 0.01 and (_kind == 'BARREL' or (max(_xs) - min(_xs) >= _w * 0.55 and max(_ys) - min(_ys) >= _d * 0.4))
    _uvs = [d.uv for d in _o.data.uv_layers[0].data]
    if not _fit or abs(min(_zs)) > 1e-4 or max(_zs) < 0.6 or not all(0 <= c <= 1 for uv in _uvs for c in uv) or len(_o.data.materials) != 1:
        _bd_bad.append((_kind, round(max(_xs) - min(_xs), 2), round(max(_ys) - min(_ys), 2), round(min(_zs), 2), round(max(_zs), 2)))
    for _c in list(_o.children):
        for _g in list(_c.children):
            bpy.data.objects.remove(_g)
        bpy.data.objects.remove(_c)
    bpy.data.objects.remove(_o)
check("Buildings: every kind fills its footprint of 4 m cells, stands on the ground and is painted from one atlas", not _bd_bad, str(_bd_bad))
_inside = []
for _kind, *_rest in addon.BUILDING_ITEMS:
    _o = addon.build_building(bpy.context, _kind)
    _volume = sum(p.center.dot(p.normal) * p.area for p in _o.data.polygons) / 3          # positive when the faces point outwards
    if _volume <= 0:
        _inside.append((_kind, round(_volume, 1)))
    for _c in list(_o.children):
        for _g in list(_c.children):
            bpy.data.objects.remove(_g)
        bpy.data.objects.remove(_c)
    bpy.data.objects.remove(_o)
check("Buildings: every face points outwards (the signed volume is positive)", not _inside, str(_inside))
_gt = addon.build_building(bpy.context, 'GUNTOWER', location=(0, 0, 0))
_aa = addon.build_building(bpy.context, 'AAGUN', location=(20, 0, 0))
check("Buildings: an anti-aircraft gun has a turning Head with barrels pointing up", any(c.name.startswith("Head") and max(v.co.z for v in c.data.vertices) > 1.5 for c in _aa.children))
_head = next(c for c in _gt.children if c.name.startswith("Head"))
_mz = next(c for c in _head.children if c.name.startswith("Muzzle"))
check("Buildings: a gun tower has a Head at its pivot with the muzzle on it", abs(_head.location.z - 1.5) < 1e-6 and _mz.location.y < -2.5 and len(_head.data.polygons) > 20)
_other = [k for k, *_r in addon.BUILDING_ITEMS if k != 'GUNTOWER']
_b = addon.build_building(bpy.context, _other[0])
check("Buildings: other buildings are one piece", not _b.children and _b["gla_footprint"][0] > 0)
_gt.select_set(True)
bpy.context.view_layer.objects.active = _gt
_bd_dir = tempfile.mkdtemp()
addon.export_item(bpy.context, _gt, os.path.join(_bd_dir, "b.glb"))
with open(os.path.join(_bd_dir, "b.glb"), "rb") as _f:
    _glb = _f.read()
_bn = [n["name"] for n in json.loads(_glb[20:20 + int.from_bytes(_glb[12:16], "little")])["nodes"]]
check("Buildings: an exported gun tower keeps its Head node", any(n.startswith("Head") for n in _bn), str(_bn))
bpy.context.scene.gla_bld_kind = 'TESLA'
check("Buildings: operator builds from the panel settings", bpy.ops.object.gla_building() == {'FINISHED'}
      and bpy.context.view_layer.objects.active.get("gla_building") == 'TESLA' and list(bpy.context.view_layer.objects.active["gla_footprint"]) == [1, 2])
