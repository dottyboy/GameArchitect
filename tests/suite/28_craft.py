# ==============================================================================
# Ships and aircraft: painted from one atlas, moving parts as children with their pivot.
print("\n--- Ships and aircraft ---")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


def _cr_free(obj):
    for _c in list(obj.children):
        for _g in list(_c.children):
            bpy.data.objects.remove(_g)
        bpy.data.objects.remove(_c)
    bpy.data.objects.remove(obj)


_cr_bad, _cr_in = [], []
for _kind, _label, _text, _group, _length in addon.CRAFT_ITEMS:
    _o = addon.build_craft(bpy.context, _kind)
    _ys = [v.co.y for v in _o.data.vertices]
    _zs = [v.co.z for v in _o.data.vertices]
    _long = max(_ys) - min(_ys)
    _uvs = [d.uv for d in _o.data.uv_layers[0].data]
    _low = min(_zs) if _group == 'AIR' else max(_zs)
    if not (0.85 * _length <= _long <= 1.15 * _length) or (_group == 'AIR' and abs(min(_zs)) > 1e-4) or (_group == 'SHIP' and not (-1.6 < min(_zs) <= 0.01 and max(_zs) > 1.8)) \
            or not all(0 <= c <= 1 for uv in _uvs for c in uv) or len(_o.data.materials) != 1 or abs(min(_ys) + max(_ys)) > 0.25 * _length:
        _cr_bad.append((_kind, round(_long, 1), round(min(_zs), 2), round(max(_zs), 2)))
    _volume = sum(p.center.dot(p.normal) * p.area for p in _o.data.polygons) / 3
    if _volume <= 0:
        _cr_in.append((_kind, round(_volume, 1)))
    _cr_free(_o)
check("Craft: every ship and aircraft has its length, floats or rests on the ground, and is painted from one atlas", not _cr_bad, str(_cr_bad))
check("Craft: every face points outwards (the signed volume is positive)", not _cr_in, str(_cr_in))
_ds = addon.build_craft(bpy.context, 'DESTROYER')
_tur = next(c for c in _ds.children if c.name.startswith("Turret"))
_mz = next(c for c in _tur.children if c.name.startswith("Muzzle"))
check("Craft: a destroyer's turret turns about a pivot on the foredeck with the muzzle on it", _tur.location.y < -6 and _tur.location.z > 2 and _mz.location.y < -4 and len(_tur.data.polygons) > 20)
_tur.rotation_euler.z = math.pi / 2
bpy.context.view_layer.update()
_off = _mz.matrix_world.translation - _tur.matrix_world.translation
check("Craft: turning the turret swings the muzzle round the pivot", abs(abs(_off.x) - 4.3) < 1e-3 and abs(_off.y) < 1e-3, str(_off))
_he = addon.build_craft(bpy.context, 'TRANSPORT')
check("Craft: a transport helicopter has a rotor at each end", sorted(c.name.split(".")[0] for c in _he.children) == ["Rotor", "Rotor_Aft"] and _he.children[0].location.y * _he.children[1].location.y < 0)
_pp = addon.build_craft(bpy.context, 'PROP')
check("Craft: a propeller plane has a Propeller part on its nose", any(c.name.startswith("Propeller") and c.location.y < -3 for c in _pp.children))
_dir = tempfile.mkdtemp()
_he.select_set(True)
bpy.context.view_layer.objects.active = _he
addon.export_item(bpy.context, _he, os.path.join(_dir, "c.glb"))
with open(os.path.join(_dir, "c.glb"), "rb") as _f:
    _glb = _f.read()
_cn = [n["name"] for n in json.loads(_glb[20:20 + int.from_bytes(_glb[12:16], "little")])["nodes"]]
check("Craft: an exported helicopter keeps its Rotor nodes", sum(n.startswith("Rotor") for n in _cn) == 2, str(_cn))
bpy.context.scene.gla_craft_kind = 'SUBMARINE'
check("Craft: operator builds from the panel settings", bpy.ops.object.gla_craft() == {'FINISHED'} and bpy.context.view_layer.objects.active.get("gla_craft") == 'SUBMARINE')
