"""Clothes for the human body (human_body.py), made from the body itself, no AI and no cloth simulation.

A garment is the part of the skin inside its lines (collar, sleeve ends, waist, hem, ankles; the character stands in
T-pose, so the arms are simply beyond some |x| and the legs below some z), cut out along those lines so its edges are
smooth, and lifted off the skin by the garment's thickness. The layers lie in order of thickness: underwear under the
trousers, the trousers under the shirt, the shirt under the coat, the trousers inside the boots. A skirt and the tails of
a coat fall from the waist like hair (see human_hair.py), kept off the legs. Every garment vertex takes the bone weights
of the skin under it, so the clothes move exactly with the body; the falling parts follow the hips and both thighs.
Everything is in the character's own (armature) space: it faces -Y, up is +Z.
"""

import math

import bmesh
import bpy
from mathutils import Vector

from .human_hair import _Skin, _boundary_loop, cut_along
from .human_springs import chain_weights, make_chains, remove_chains

TOP_ITEMS = (('NONE', "No top", ""), ('TSHIRT', "T-shirt", "Short sleeves"), ('SHIRT', "Shirt", "Long sleeves"),
             ('COAT', "Coat", "Long sleeves, a high collar and tails to the knees"))
BOTTOM_ITEMS = (('NONE', "No bottom", ""), ('UNDERWEAR', "Underwear", "Briefs"), ('SHORTS', "Shorts", "Above the knee"),
                ('TROUSERS', "Trousers", "Down to the ankles"), ('SKIRT', "Skirt", "From the waist to below the knee"))
FEET_ITEMS = (('NONE', "Barefoot", ""), ('SHOES', "Shoes", ""), ('BOOTS', "Boots", "Up the shin"))
# thickness off the skin: the order of the layers
_GAP = {'UNDERWEAR': 0.002, 'SHORTS': 0.006, 'TROUSERS': 0.006, 'SKIRT': 0.005, 'TSHIRT': 0.009, 'SHIRT': 0.009,
        'COAT': 0.018, 'SHOES': 0.005, 'BOOT_FOOT': 0.007, 'BOOT_SHAFT': 0.011}


_LEGS = ("Hips", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg")


def _smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _landmarks(rig):
    b = rig.data.bones
    get = lambda n: b["mixamorig:" + n].head_local
    return {"neck": get("Neck").z, "neck_y": get("Neck").y, "shoulder_x": get("LeftArm").x, "elbow_x": get("LeftForeArm").x,
            "wrist_x": get("LeftHand").x, "hips": get("Hips").z, "upleg": get("LeftUpLeg").z, "knee": get("LeftLeg").z,
            "ankle": get("LeftFoot").z, "hip_x": get("LeftUpLeg").x, "ankle_x": get("LeftFoot").x, "ankle_y": get("LeftFoot").y,
            "hip_y": get("LeftUpLeg").y, "arm_y": get("LeftArm").y, "arm_z": get("LeftArm").z, "hand_z": get("LeftHand").z,
            "hand_y": get("LeftHand").y, "chest": get("Spine2").z}


def _axis_distance(p, a, b):
    """-> (distance of p from the line a-b, the nearest point on it, how far along it 0..1)."""
    d = b - a
    t = max(0.0, min(1.0, (p - a).dot(d) / d.length_squared))
    near = a + d * t
    return (p - near).length, near, t


def _limbs(m):
    """The leg and arm axes of both sides (the character stands in T-pose)."""
    legs, arms = {}, {}
    for side in (1.0, -1.0):
        legs[side] = (Vector((side * m["hip_x"], m["hip_y"], m["upleg"])), Vector((side * m["ankle_x"], m["ankle_y"], m["ankle"])))
        arms[side] = (Vector((side * m["shoulder_x"], m["arm_y"], m["arm_z"])), Vector((side * m["wrist_x"], m["hand_y"], m["hand_z"])))
    return legs, arms


def _widest(skin, axis, t0, t1, side):
    """The largest distance of this limb's skin (its own side only) from its axis between t0 and t1 along it."""
    a, b = axis
    best = 0.0
    for co in skin.co:
        if co.x * side <= 0:
            continue
        dist, _near, t = _axis_distance(co, a, b)
        if t0 <= t <= t1 and dist < 0.09:
            best = max(best, dist)
    return best


def _loosen(out, kind, m, skin, tucked):
    """Cloth that hangs instead of clinging: trouser legs straight down from the calf's widest, sleeves straight from the
    forearm's widest, a shirt that falls from the chest. Only moves cloth outwards."""
    legs, arms = _limbs(m)
    extra = {'COAT': 0.014, 'SHIRT': 0.008, 'TSHIRT': 0.008, 'TROUSERS': 0.008, 'SHORTS': 0.012}.get(kind)
    if extra is None:
        return
    boot_top = m["knee"] - 0.12
    if kind in ('TROUSERS', 'SHORTS'):
        knee_t = {s: (m["upleg"] - m["knee"]) / (m["upleg"] - m["ankle"]) for s in legs}
        straight = {s: _widest(skin, legs[s], knee_t[s], 0.95, s) + extra for s in legs}
        for v in out.verts:
            if v.co.z > m["upleg"] - 0.05:
                continue
            side = 1.0 if v.co.x > 0 else -1.0
            dist, near, t = _axis_distance(v.co, *legs[side])
            want = straight[side] * min(1.0, max(0.0, (t - 0.15) / (knee_t[side] - 0.15)))   # from the thigh to the knee
            if kind == 'SHORTS':
                want = dist + extra * min(1.0, max(0.0, (t - 0.1) / 0.3))
            if tucked and v.co.z < boot_top + 0.06:                                            # into the boots
                want *= max(0.0, min(1.0, (v.co.z - boot_top) / 0.06))
            if dist < want and dist > 1e-6:
                v.co = near + (v.co - near) * (want / dist)
    if kind in ('SHIRT', 'COAT', 'TSHIRT'):
        elbow_t = (m["elbow_x"] - m["shoulder_x"]) / (m["wrist_x"] - m["shoulder_x"])
        straight = {s: _widest(skin, arms[s], elbow_t, 0.95, s) + extra for s in arms}
        for v in out.verts:
            if abs(v.co.x) < m["shoulder_x"]:
                continue
            side = 1.0 if v.co.x > 0 else -1.0
            dist, near, t = _axis_distance(v.co, *arms[side])
            want = straight[side] * min(1.0, max(0.0, t / elbow_t))
            if dist < want and dist > 1e-6:
                v.co = near + (v.co - near) * (want / dist)
        # below the chest the cloth hangs from it: halfway between the body's waist and the chest's reach
        torso = [v for v in out.verts if abs(v.co.x) < m["hip_x"] * 1.6 and v.co.z < m["chest"]]
        reach = {}
        for v in out.verts:
            if abs(v.co.x) < m["shoulder_x"] and m["chest"] - 0.02 < v.co.z < m["chest"] + 0.12:
                key = round(math.atan2(v.co.x, v.co.y - m["arm_y"]) / 0.2)
                reach[key] = max(reach.get(key, 0.0), Vector((v.co.x, v.co.y - m["arm_y"])).length)
        for v in torso:
            flat = Vector((v.co.x, v.co.y - m["arm_y"]))
            key = round(math.atan2(v.co.x, v.co.y - m["arm_y"]) / 0.2)
            want = 0.5 * (flat.length + reach.get(key, flat.length))
            if flat.length < want and flat.length > 1e-6:
                flat = flat * (want / flat.length)
                v.co.x, v.co.y = flat.x, flat.y + m["arm_y"]


def _field(kind, m):
    """The garment's region as a function of position: > 0 inside, piecewise linear so its edges can be cut where it is 0."""
    def collar(co, drop):                                 # lower in front
        return m["neck"] - drop - co.z - 0.35 * max(0.0, m["neck_y"] - co.y)

    if kind in ('TSHIRT', 'SHIRT', 'COAT'):
        sleeve = {'TSHIRT': m["shoulder_x"] + 0.45 * (m["elbow_x"] - m["shoulder_x"]),
                  'SHIRT': m["wrist_x"] - 0.015, 'COAT': m["wrist_x"] - 0.03}[kind]
        hem = m["upleg"] + (0.0 if kind == 'COAT' else -0.02)
        drop = -0.015 if kind == 'COAT' else 0.012
        return lambda co: min(collar(co, drop), sleeve - abs(co.x), co.z - hem)
    if kind in ('TROUSERS', 'SHORTS', 'UNDERWEAR'):
        top = m["hips"] + (0.04 if kind != 'UNDERWEAR' else 0.0)
        low = {'TROUSERS': m["ankle"] + 0.04, 'SHORTS': m["knee"] + 0.1, 'UNDERWEAR': m["upleg"] - 0.1}[kind]
        return lambda co: min(top - co.z, co.z - low)
    if kind == 'SKIRT':
        return lambda co: min(m["hips"] + 0.05 - co.z, co.z - (m["upleg"] - 0.02))
    if kind in ('SHOES', 'BOOT_FOOT'):                    # the foot below the ankle (a boot's shaft overlaps it)
        top = m["ankle"] + 0.015
        return lambda co: top - co.z
    if kind == 'BOOT_SHAFT':                              # from the ankle up the shin, following the leg
        return lambda co: min(m["knee"] - 0.12 - co.z, co.z - (m["ankle"] - 0.005))
    raise ValueError(kind)


def _cloth_material(name, colour):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False                      # one layer of cloth: its inside shows at the openings
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = tuple(colour) + (1.0,)
        bsdf.inputs["Roughness"].default_value = 0.85
    mat.diffuse_color = tuple(colour) + (1.0,)
    return mat


def _body_bmesh(pieces):
    """The whole skin (all pieces of a split body joined, the caps left out) with its bone weights by name."""
    bm = bmesh.new()
    names = {g.index: g.name for g in pieces[0].vertex_groups}
    for piece in pieces:
        bm.from_mesh(piece.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index > 0], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    return bm, names


def _garment(context, rig, pieces, skin, kind, colour, m, falls_to=None, tucked=False):
    bm, names = _body_bmesh(pieces)
    deform = bm.verts.layers.deform.verify()
    inside = _field(kind, m)
    value = cut_along(bm, {v: inside(v.co) for v in bm.verts})
    bm.normal_update()
    keep = [f for f in bm.faces if all(value.get(v, -1.0) >= 0.0 for v in f.verts)]
    if not keep:
        bm.free()
        return None
    gap = _GAP[kind]
    out = bmesh.new()
    out_deform = out.verts.layers.deform.verify()
    made = {}
    for face in keep:
        for v in face.verts:
            if v not in made:
                nv = out.verts.new(skin.outside(v.co + v.normal * gap, gap * 0.8))
                for gi, w in v[deform].items():
                    nv[out_deform][gi] = w
                made[v] = nv
    for face in keep:
        out.faces.new([made[v] for v in face.verts])
    _loosen(out, kind, m, skin, tucked)
    if kind in ('SHOES', 'BOOT_FOOT'):
        # a shoe is one shape around the foot, not five toes: the hull of each foot, open at the top, lifted off it
        top_z = max(v.co.z for v in out.verts)
        for side in (1.0, -1.0):
            verts = [v for v in out.verts if v.co.x * side > 0]
            if len(verts) < 4:
                continue
            for f in {f for v in verts for f in v.link_faces}:
                out.faces.remove(f)
            hull = bmesh.ops.convex_hull(out, input=verts)
            unused = [g for g in hull.get("geom_interior", []) + hull.get("geom_unused", []) if isinstance(g, bmesh.types.BMVert)]
            bmesh.ops.delete(out, geom=unused, context='VERTS')
        bmesh.ops.delete(out, geom=[f for f in out.faces if all(v.co.z > top_z - 0.004 for v in f.verts)], context='FACES')
        bmesh.ops.delete(out, geom=[e for e in out.edges if not e.link_faces], context='EDGES')
        bmesh.ops.delete(out, geom=[v for v in out.verts if not v.link_faces], context='VERTS')
        bmesh.ops.recalc_face_normals(out, faces=out.faces)
        out.normal_update()
        for nv in out.verts:
            nv.co = nv.co + nv.normal * gap
            nv.co.z = max(nv.co.z, -0.004)               # a flat sole, just under the floor line
    loop = _boundary_loop(keep, key=lambda vs: -sum(v.co.z for v in vs) / len(vs)) if falls_to is not None else []   # the lowest
    bm.free()

    if falls_to is not None and loop:
        # the lowest loop around the hips: a skirt (or coat tails) falls from it, flaring, off the legs
        low = [v for v in loop]
        rows = 10
        by_name = {n: i for i, n in names.items()}
        hips, left, right = (by_name.get("mixamorig:" + n) for n in ("Hips", "LeftUpLeg", "RightUpLeg"))
        centre_y = sum(made[v].co.y for v in low) / len(low)
        columns = []
        for v in low:
            start = made[v].co.copy()
            out_dir = Vector((start.x, start.y - centre_y, 0.0))
            out_dir = out_dir.normalized() if out_dir.length > 1e-6 else Vector((0, 1, 0))
            column = [made[v]]
            for k in range(1, rows + 1):
                t = k / rows
                p = Vector((start.x, start.y, start.z + (falls_to - start.z) * t)) + out_dir * ((0.13 if kind == 'SKIRT' else 0.09) * t)
                nv = out.verts.new(skin.outside(p, gap + 0.01))
                if None not in (hips, left, right):
                    # the front follows the thighs, the back mostly the hips (so sitting does not blow it out
                    # behind), each side more its own thigh (+X is the left)
                    # the front follows the thighs from the top on (or a raised thigh goes through it), almost wholly at
                    # the hem, and each half mostly its own leg
                    front = max(0.0, -out_dir.y)
                    share = (0.25 + 0.75 * t) * (0.15 + 0.8 * front)
                    own = max(0.0, min(1.0, 0.5 + 0.9 * out_dir.x))
                    mix = {hips: 1.0 - share, left: share * own, right: share * (1.0 - own)}
                    # cloth close to a leg goes with that leg (a raised thigh cannot go through it, a seated lap
                    # carries the front); away from the legs the blend of the hips and both thighs above
                    at, _n, _i, dist = skin.tree.find_nearest(nv.co)
                    if at is not None:
                        near = {by_name[n]: w for n, w in skin.weights_near(nv.co).items()
                                if n.split(":")[-1] in _LEGS and n in by_name}
                        total = sum(near.values())
                        if total > 0.05:
                            follow = 1.0 - _smooth(0.04, 0.22, dist)
                            mix = {g: mix.get(g, 0.0) * (1.0 - follow) for g in set(mix) | set(near)}
                            for g, w in near.items():
                                mix[g] += follow * w / total
                    for g, w in mix.items():
                        if w > 0.005:
                            nv[out_deform][g] = w
                column.append(nv)
            columns.append(column)
        for i in range(len(columns)):
            a, b = columns[i], columns[(i + 1) % len(columns)]
            for k in range(rows):
                out.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
        if rig.get("gla_springs") and len(columns) >= 4:
            # spring-bone chains down the cloth: the falling part hangs on them instead of the legs
            prefix = "cloth_" + kind.lower()
            count = 12 if kind == 'SKIRT' else 10
            picks = [columns[round(i * len(columns) / count) % len(columns)] for i in range(count)]
            def hang_from(top):
                # the front and the sides hang from the thigh of their side (so they follow the legs even where no
                # spring runs), the back from the hips
                if top.y - centre_y < 0.03 and abs(top.x) > 0.02:
                    return "mixamorig:LeftUpLeg" if top.x > 0 else "mixamorig:RightUpLeg"
                return "mixamorig:Hips"
            chains = make_chains(context, rig, prefix, [(col[0].co.copy(), col[-1].co.copy()) for col in picks],
                                 hang_from, (0.0, centre_y))
            start = max(names) + 1
            for k, bone in enumerate(b for ch in chains for b in ch[3]):
                names[start + k] = bone
                by_name[bone] = start + k
            for col in columns:
                for nv in col[1:]:
                    nv[out_deform].clear()
                    for bone, w in chain_weights(nv.co, chains, (0.0, centre_y)).items():
                        nv[out_deform][by_name[bone]] = w

    bmesh.ops.recalc_face_normals(out, faces=out.faces)
    name = "Cloth_" + kind.title()
    mesh = bpy.data.meshes.new(name)
    out.to_mesh(mesh)
    out.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(_cloth_material("GLA_%s_%s" % (name, rig.name), colour))
    obj = bpy.data.objects.new(name, mesh)
    obj["gla_part"] = name
    obj["gla_cloth"] = kind
    for collection in rig.users_collection:
        collection.objects.link(obj)
    obj.parent = rig
    obj.matrix_parent_inverse = pieces[0].matrix_parent_inverse.copy()
    for gi in sorted(names):
        obj.vertex_groups.new(name=names[gi])
    obj.modifiers.new("Armature", 'ARMATURE').object = rig
    return obj


def dress(context, rig, top='NONE', bottom='NONE', feet='NONE', colours=None):
    """Replaces the character's clothes. `colours`: {'top', 'bottom', 'feet'} (linear RGB). -> the garments made."""
    colours = colours or {}
    for child in list(rig.children):
        if str(child.get("gla_part", "")).startswith("Cloth_"):
            bpy.data.objects.remove(child, do_unlink=True)
    for prefix in ("cloth_skirt", "cloth_coat"):
        remove_chains(context, rig, prefix)
    pieces = [c for c in rig.children if c.type == 'MESH' and str(c.get("gla_part", "")).startswith("Body")]
    if not pieces:
        raise ValueError("Clothes need a human body (Body: Human (MPFB))")
    skin = _Skin(pieces)
    m = _landmarks(rig)
    made = []
    for kind, slot, falls in ((bottom, 'bottom', m["knee"] - 0.08 if bottom == 'SKIRT' else None),
                              (feet, 'feet', None),
                              (top, 'top', m["knee"] + 0.02 if top == 'COAT' else None)):
        if kind == 'NONE':
            continue
        colour = colours.get(slot, (0.2, 0.2, 0.25))
        if kind == 'BOOTS':                               # a shaft that follows the leg on a shoe-like foot, one object
            obj = _garment(context, rig, pieces, skin, 'BOOT_SHAFT', colour, m)
            foot = _garment(context, rig, pieces, skin, 'BOOT_FOOT', colour, m)
            if obj is not None and foot is not None:
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                bm.from_mesh(foot.data)
                bm.to_mesh(obj.data)
                bm.free()
                mesh = foot.data
                bpy.data.objects.remove(foot, do_unlink=True)
                bpy.data.meshes.remove(mesh)
                obj.name = obj.data.name = obj["gla_part"] = "Cloth_Boots"
                obj["gla_cloth"] = 'BOOTS'
        else:
            obj = _garment(context, rig, pieces, skin, kind, colour, m, falls, tucked=feet == 'BOOTS')
        if obj is not None:
            made.append(obj)
    # hair made before these clothes would lie under them: grow it again over them, the same style and colour
    hair = next((c for c in rig.children if c.get("gla_part") == "Hair"), None)
    if hair is not None:
        from .human_hair import add_hair
        add_hair(context, rig, hair["gla_hair"], tuple(hair.get("gla_hair_colour", (0.12, 0.07, 0.04))), int(hair.get("gla_hair_seed", 0)))
    context.view_layer.update()
    return made
