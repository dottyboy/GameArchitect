"""A real human body for the Humanoid generator, made by MPFB (MakeHuman for Blender, installed separately from
extensions.blender.org): one skinned mesh on a Mixamo-named skeleton in T-pose, so the generator's animation retargeting
and export work on it as they do on the action figure.

MPFB's own Mixamo rig and weights are the start. On a copy of the body: the shape keys are baked, only the skin surface
is kept, the weights are smoothed, the arms are posed straight out (T-pose) and baked into the mesh, and a fresh skeleton
is built on the body's joints, with the fixes the raw rig needs (ball of the foot inside the foot, collarbones low enough,
finger joints inside the fingers, continuous chains, exact left/right symmetry). Nothing of MPFB ships with this add-on.
The character faces -Y, its left side is +X.
"""

import importlib
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

CHARACTER_NAME = "Humanoid"
BODY_ITEMS = (('FIGURE', "Action figure", "A rigid part on every bone, like a robot or a toy"),
              ('HUMAN', "Human (MPFB)", "One skinned human body from MPFB, with sliders for gender, age, muscle and weight"))
# MPFB's macro sliders (0..1) and their defaults
HUMAN_SLIDERS = (("gender", "Gender (female - male)", 1.0), ("age", "Age", 0.5), ("muscle", "Muscle", 0.5),
                 ("weight", "Weight", 0.5), ("height", "Height", 0.5), ("proportions", "Proportions", 0.5),
                 ("cupsize", "Cup size", 0.5), ("firmness", "Firmness", 0.5))


class MPFBMissing(ValueError):
    pass


def mpfb_services():
    """(HumanService, TargetService) of the installed MPFB, wherever the extension repository put it."""
    candidates = ["bl_ext.blender_org.mpfb", "bl_ext.user_default.mpfb"]
    candidates += sorted({k.rsplit(".services", 1)[0] for k in sys.modules
                          if k.startswith("bl_ext.") and k.endswith(".mpfb.services")})
    for base in candidates:
        try:
            human = importlib.import_module(base + ".services.humanservice")
            target = importlib.import_module(base + ".services.targetservice")
            return human.HumanService, target.TargetService
        except Exception:                                  # noqa: BLE001 -- any failure means: not this one
            continue
    raise MPFBMissing("MPFB is not installed or not enabled: Edit > Preferences > Get Extensions, search 'MPFB', Install")


def mpfb_available():
    try:
        mpfb_services()
        return True
    except MPFBMissing:
        return False


def _capture_eyes(obj):
    eyes = {}
    for side in ("l", "r"):
        group = obj.vertex_groups.get("helper-%s-eye" % side)
        if not group:
            continue
        points = [obj.matrix_world @ v.co for v in obj.data.vertices if any(g.group == group.index for g in v.groups)]
        if points:
            centre = sum(points, Vector()) / len(points)
            eyes[side] = (centre, (max(p.x for p in points) - min(p.x for p in points)) / 2)
    return eyes


def _smooth_weights(mesh, groups, iterations):
    """Averages every vertex's weights with its neighbours', then keeps the four largest, normalised."""
    if not iterations:
        return
    count = len(mesh.vertices)
    near = [[] for _ in range(count)]
    for edge in mesh.edges:
        a, b = edge.vertices
        near[a].append(b)
        near[b].append(a)
    weights = [{g.group: g.weight for g in v.groups} for v in mesh.vertices]
    for _ in range(iterations):
        nxt = []
        for i in range(count):
            acc = {}
            for gi, w in weights[i].items():
                acc[gi] = acc.get(gi, 0.0) + 0.5 * w
            if near[i]:
                share = 0.5 / len(near[i])
                for j in near[i]:
                    for gi, w in weights[j].items():
                        acc[gi] = acc.get(gi, 0.0) + share * w
            nxt.append(acc)
        weights = nxt
    for group in groups:
        group.remove(list(range(count)))
    for i in range(count):
        top = sorted(weights[i].items(), key=lambda kv: -kv[1])[:4]
        total = sum(w for _, w in top) or 1.0
        for gi, w in top:
            if w / total > 0.01:
                groups[gi].add([i], w / total, 'REPLACE')


def _material(name, colour, roughness=0.5):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = tuple(colour) + (1.0,)
        bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = tuple(colour) + (1.0,)
    return mat


def _activate(context, obj):
    for other in context.view_layer.objects:
        other.select_set(False)
    context.view_layer.objects.active = obj
    obj.select_set(True)


def build_human(context, sliders=None, skin=(0.55, 0.33, 0.22), location=(0, 0, 0), replace=None, smooth=4):
    """-> the armature (named Humanoid, like the action figure's), with the body mesh "Body" and the eyes skinned to it.
    `sliders`: MPFB's macro values 0..1 by name (see HUMAN_SLIDERS). `replace`: an earlier character to take the place of."""
    Human, _Target = mpfb_services()
    values = {name: default for name, _label, default in HUMAN_SLIDERS}
    values.update(sliders or {})
    if replace is not None:
        location = replace.location.copy()
        for child in list(replace.children_recursive):
            bpy.data.objects.remove(child, do_unlink=True)
        data = replace.data
        bpy.data.objects.remove(replace, do_unlink=True)
        bpy.data.armatures.remove(data)
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    view_layer = context.view_layer
    before = set(bpy.data.objects)
    macro = {k: values[k] for k in ("gender", "age", "muscle", "weight", "height", "proportions", "cupsize", "firmness")}
    macro["race"] = {"asian": 0.33, "caucasian": 0.34, "african": 0.33}
    base = Human.create_human(mask_helpers=True, detailed_helpers=True, extra_vertex_groups=True, feet_on_ground=True,
                              scale=0.1, macro_detail_dict=macro)
    try:
        _activate(context, base)
        rig = Human.add_builtin_rig(base, "mixamo", import_weights=True)
        _activate(context, base)
        if base.data.shape_keys:
            bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
        eyes = _capture_eyes(base)

        # ---- the skin surface only, on a mesh of its own
        work = base.copy()
        work.data = base.data.copy()
        context.scene.collection.objects.link(work)
        for modifier in list(work.modifiers):
            work.modifiers.remove(modifier)
        work.parent = None
        work.matrix_world = base.matrix_world.copy()
        body_group = work.vertex_groups["body"].index
        bm = bmesh.new()
        bm.from_mesh(work.data)
        deform = bm.verts.layers.deform.verify()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if body_group not in v[deform]], context='VERTS')
        bm.to_mesh(work.data)
        bm.free()
        for group in list(work.vertex_groups):
            if not group.name.startswith("mixamorig:"):
                work.vertex_groups.remove(group)
        _smooth_weights(work.data, list(work.vertex_groups), smooth)

        # ---- arms straight out (T-pose): pose the bones, then bake the pose into the mesh by skinning it by hand
        _activate(context, rig)
        bpy.ops.object.mode_set(mode='POSE')
        wm = rig.matrix_world
        for side in ("Left", "Right"):
            for part in ("Arm", "ForeArm", "Hand"):   # MPFB's elbow bends forward: all three horizontal, or the bones leave the arm
                pose_bone = rig.pose.bones["mixamorig:%s%s" % (side, part)]
                along = (wm.to_3x3() @ (pose_bone.tail - pose_bone.head)).normalized()
                outward = 1.0 if (wm @ pose_bone.head).x > 0 else -1.0
                turn = along.rotation_difference(Vector((outward, 0, 0))).to_matrix().to_4x4()
                m = wm @ pose_bone.matrix
                at = m.translation.copy()
                m.translation = Vector()
                m = turn @ m
                m.translation = at
                pose_bone.matrix = wm.inverted() @ m
                view_layer.update()
        bpy.ops.object.mode_set(mode='OBJECT')
        view_layer.update()
        rig_inv = rig.matrix_world.inverted()
        moved = {pb.name: pb.matrix @ rig.data.bones[pb.name].matrix_local.inverted() for pb in rig.pose.bones}
        mw, mwi = work.matrix_world.copy(), work.matrix_world.inverted()
        names = {g.index: g.name for g in work.vertex_groups}
        placed = []
        for v in work.data.vertices:
            p = rig_inv @ (mw @ v.co)
            acc, total = Vector(), 0.0
            for g in v.groups:
                acc += g.weight * (moved[names[g.group]] @ p)
                total += g.weight
            placed.append(mwi @ (rig.matrix_world @ (acc / total if total > 1e-6 else p)))
        for v, co in zip(work.data.vertices, placed):
            v.co = co
        work.data.update()
        heads = {pb.name: rig.matrix_world @ pb.head for pb in rig.pose.bones}
        tails = {pb.name: rig.matrix_world @ pb.tail for pb in rig.pose.bones}
        rolls = {pb.name: (rig.matrix_world.to_3x3() @ pb.matrix.to_3x3()).col[2].normalized() for pb in rig.pose.bones}
        hierarchy = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
        order = sorted(hierarchy, key=lambda n: len(rig.data.bones[n].parent_recursive))
        _activate(context, work)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    finally:
        for obj in set(bpy.data.objects) - before:
            if obj.name in bpy.data.objects and obj is not locals().get("work"):
                bpy.data.objects.remove(obj, do_unlink=True)

    # ---- joints the raw rig gets wrong
    zs = [v.co.z for v in work.data.vertices]
    tall = max(zs) - min(zs)

    def inside(p, depth=0.004):
        _ok, at, normal, _i = work.closest_point_on_mesh(p)
        return at - normal * depth if (p - at).dot(normal) > -0.002 else p

    def centred(p):
        """Centred in the (thin) foot across its width and thickness, with short rays through its own walls."""
        p = p.copy()
        _ok, at, normal, _i = work.closest_point_on_mesh(p)
        if (p - at).dot(normal) > -0.004:
            p = at - normal * 0.006
        for _ in range(3):
            for axis in (0, 2):
                d = Vector((1, 0, 0)) if axis == 0 else Vector((0, 0, 1))
                a, b = work.ray_cast(p, d, distance=0.08), work.ray_cast(p, -d, distance=0.08)
                if a[0] and b[0]:
                    p[axis] = (a[1][axis] + b[1][axis]) / 2
        return p

    for side in ("Left", "Right"):
        toe = "mixamorig:%sToeBase" % side
        if toe in heads:                                  # ball of the foot: ~70 % of the foot from the heel, inside the foot
            h = heads[toe]
            foot = [v.co for v in work.data.vertices if v.co.z < 0.07 * tall and abs(v.co.x - h.x) < 0.06 * tall]
            if foot:
                heel, tip = max(p.y for p in foot), min(p.y for p in foot)
                h = Vector((h.x, heel + 0.70 * (tip - heel), h.z))
            heads[toe] = inside(centred(h), 0.006)
        collar = "mixamorig:%sShoulder" % side         # the collarbone's inner end ~2.8 % of the height below the neck
        if collar in heads and "mixamorig:Neck" in heads and heads[collar].z > heads["mixamorig:Neck"].z - 0.028 * tall:
            heads[collar] = inside(Vector((heads[collar].x, heads[collar].y, heads["mixamorig:Neck"].z - 0.028 * tall)), 0.006)
    for name in heads:
        if any(k in name for k in ("HandThumb", "HandIndex", "HandMiddle", "HandRing", "HandPinky")):
            heads[name], tails[name] = inside(heads[name]), inside(tails[name])

    # ---- the skeleton: continuous chains, exactly mirrored
    children = {n: [c for c in order if hierarchy[c] == n] for n in order}
    main_child = {}
    for name in order:
        kids = children[name]
        if len(kids) == 1:
            main_child[name] = kids[0]
        else:
            want = {"mixamorig:Hips": "Spine", "mixamorig:Spine2": "Neck"}.get(name, "HandMiddle1" if name.endswith("Hand") else None)
            main_child[name] = next((c for c in kids if want and c.endswith(want)), None)
    arm_data = bpy.data.armatures.new(CHARACTER_NAME)
    arm = bpy.data.objects.new(CHARACTER_NAME, arm_data)
    arm["gla_character"] = True
    arm["gla_body"] = 'HUMAN'
    for key, value in values.items():
        arm["gla_" + key] = float(value)
    context.scene.collection.objects.link(arm)
    _activate(context, arm)
    bpy.ops.object.mode_set(mode='EDIT')
    bones = {}
    for name in order:
        bone = arm_data.edit_bones.new(name)
        bone.head = heads[name]
        child = main_child[name]
        if child is not None:
            bone.tail = heads[child]
        else:
            tip = inside(tails[name]) if not children[name] else tails[name]
            bone.tail = tip if (tip - heads[name]).length > 0.005 else heads[name] + (tails[name] - heads[name]).normalized() * 0.02
        if (bone.tail - bone.head).length < 1e-4:
            bone.tail = bone.head + Vector((0, 0, 0.02))
        bone.parent = bones.get(hierarchy[name])
        bones[name] = bone
    def mirrored(p):                                      # about the character's own axis, x = 0
        return Vector((-p.x, p.y, p.z))
    for name, bone in bones.items():
        if ":Left" in name and name.replace(":Left", ":Right") in bones:
            other = bones[name.replace(":Left", ":Right")]
            for attr in ("head", "tail"):
                mean = (getattr(bone, attr) + mirrored(getattr(other, attr))) / 2
                setattr(bone, attr, mean)
                setattr(other, attr, mirrored(mean))
    for name, bone in bones.items():
        bone.align_roll(rolls[name])                     # MPFB's Mixamo twist, so the limbs bend the usual way
    bpy.ops.object.mode_set(mode='OBJECT')

    # ---- the body and the eyes on the skeleton
    work.name = "Body"
    work.data.name = "Body"
    work["gla_part"] = "Body"
    work.data.materials.clear()
    work.data.materials.append(_material("GLA_Skin", skin))
    for poly in work.data.polygons:
        poly.use_smooth = True
    work.parent = arm
    work.matrix_parent_inverse = arm.matrix_world.inverted()
    work.modifiers.new("Armature", 'ARMATURE').object = arm
    head_bone = "mixamorig:Head"
    for side, (centre, radius) in eyes.items():
        eye = _eye("Eye_" + ("L" if side == "l" else "R"), centre, radius * 0.95)
        context.scene.collection.objects.link(eye)
        eye.parent = arm
        eye.matrix_parent_inverse = arm.matrix_world.inverted()
        group = eye.vertex_groups.new(name=head_bone)
        group.add(list(range(len(eye.data.vertices))), 1.0, 'REPLACE')
        eye.modifiers.new("Armature", 'ARMATURE').object = arm
        eye["gla_part"] = eye.name
    arm.location = location
    view_layer.update()
    _activate(context, arm)
    return arm


def _eye(name, centre, radius):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(_material("GLA_Eye_White", (0.85, 0.85, 0.82), 0.2))
    mesh.materials.append(_material("GLA_Eye_Iris", (0.05, 0.03, 0.02), 0.1))
    for poly in mesh.polygons:                            # the iris looks forward (-Y)
        poly.material_index = 1 if poly.normal.y < -0.8 else 0
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = centre
    return obj
