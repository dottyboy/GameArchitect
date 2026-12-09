# ==============================================================================
# Proving grounds: obstacle courses and the crossing check.
print("\n--- Proving grounds ---")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
_pg_bad = []
for _kind in addon.COURSE_KINDS + ('MIXED',):
    for _d in (0.0, 0.5, 1.0):
        for _seed in (1, 2):
            if not addon.course_reachable(addon.build_course(_kind, _d, _seed)):
                _pg_bad.append((_kind, _d, _seed))
check("Proving ground: every course at every difficulty can be crossed", not _pg_bad, str(_pg_bad))


def _impossible(change):
    _c = addon.build_course('GAPS', 0.5, 1)
    change(_c["boxes"])
    return addon.course_reachable(_c)


def _widen(boxes):
    for _b in boxes[2:]:
        _b.y0 += 4.0
        _b.y1 += 4.0


def _wall(boxes):
    boxes.insert(1, addon.Box(-5, 0.5, -0.5, 5, 1.0, 3.0, 'obstacle'))


check("Proving ground: the check refuses a gap that is too wide", not _impossible(_widen))
check("Proving ground: the check refuses a wall that is too high", not _impossible(_wall))
_c = addon.build_course('TUNNEL', 1.0, 1)
check("Proving ground: the tunnel leaves room to stand", addon.course_reachable(_c))
_ceil = next(b for b in _c["boxes"] if b.role == 'ceiling')
_ceil.z0 = 1.2
check("Proving ground: the check refuses a ceiling that is too low", not addon.course_reachable(_c))
_a = addon.build_course('MIXED', 0.7, 5)
_b = addon.build_course('MIXED', 0.7, 5)
_c2 = addon.build_course('MIXED', 0.7, 6)
_sig = lambda c: [(b.x0, b.y0, b.z1) for b in c["boxes"]]
check("Proving ground: the same seed gives the same course", _sig(_a) == _sig(_b) and _sig(_a) != _sig(_c2))
_easy, _hard = addon.build_course('GAPS', 0.0, 1), addon.build_course('GAPS', 1.0, 1)
_gap = lambda c: max(c["boxes"][i + 1].y0 - c["boxes"][i].y1 for i in range(1, len(c["boxes"]) - 2))
check("Proving ground: difficulty widens the gaps", _gap(_hard) > _gap(_easy) + 1.0, "%s %s" % (_gap(_easy), _gap(_hard)))
_obj = addon.build_proving_ground(bpy.context, 'MIXED', 0.5, 3, location=(10, 0, 0))
_info = json.loads(_obj["gla_course"])
_names = sorted(c.name for c in _obj.children)
check("Proving ground: object with materials, start and goal markers", _names == ["GLA_Goal", "GLA_Start"] and len(_obj.data.materials) == 6
      and len(_obj.data.polygons) > 100 and abs(_obj.matrix_world.translation.x - 10) < 1e-6 and _info["goal"][1] > 40, "%s %s" % (_names, _info))
_obj = addon.build_proving_ground(bpy.context, 'STEPS', 0.5, 3)
check("Proving ground: a new course replaces the old one", len([o for o in bpy.data.objects if o.name.startswith(addon.PROVING_OBJECT_NAME)]) == 1)
bpy.context.scene.gla_course_kind = 'BEAM'
check("Proving ground: operator builds from the panel settings", bpy.ops.object.gla_proving_ground() == {'FINISHED'}
      and json.loads(bpy.data.objects[addon.PROVING_OBJECT_NAME]["gla_course"])["kind"] == 'BEAM')
