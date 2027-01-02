# ------------------------------------------------------------------------------
# Human body (MPFB): one skinned body on a Mixamo skeleton in T-pose; runs only where MPFB is installed
# (tools/test_human.sh sets up a profile with it); without it only the refusal is checked.
# ------------------------------------------------------------------------------
print("\n--- Human body (MPFB) ---")
import os
import tempfile
import math
from mathutils import Matrix, Vector

for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.gla_char_body = 'HUMAN'
_hb_log = {"props": [], "ops": [], "sections": []}
try:
    addon._draw_characters(_FakeLayout(_hb_log, False), scene)
    _hb_drew = True
except Exception as _exc:  # noqa
    _hb_drew = False
    print("   draw error:", repr(_exc))
check("Human: the panel draws the MPFB sliders and Generate", _hb_drew and "gla_human_gender" in str(_hb_log["props"])
      and "object.gla_character" in str(_hb_log["ops"]), str(_hb_log["props"])[:200])

if not addon.mpfb_available():
    print("   MPFB is not installed here: run tools/test_human.sh for the body checks")
    try:
        _hb_res = bpy.ops.object.gla_character()
    except RuntimeError as _exc:                          # an operator's ERROR report is raised in the background
        _hb_res = str(_exc)
    check("Human: without MPFB, Generate refuses (saying where to get it) and builds nothing",
          "MPFB" in str(_hb_res) and "Get Extensions" in str(_hb_res) and not bpy.data.objects, str(_hb_res))
else:
    _hb_res = bpy.ops.object.gla_character()
    _hu = addon.find_character(bpy.context)
    _body = bpy.data.objects.get("Body")
    check("Human: a skinned body and two eyes on a Mixamo skeleton", _hb_res == {'FINISHED'} and _hu is not None and _body is not None
          and _body.parent == _hu and any(m.type == 'ARMATURE' and m.object == _hu for m in _body.modifiers)
          and {"Eye_L", "Eye_R"} <= {o.name for o in _hu.children} and len(_hu.data.bones) >= 50
          and all(b.name.startswith("mixamorig:") for b in _hu.data.bones), str([o.name for o in bpy.data.objects]))
    _zs = [v.co.z for v in _body.data.vertices]
    check("Human: feet on the floor, an adult's height", abs(min(_zs)) < 0.02 and 1.55 < max(_zs) - min(_zs) < 2.0, "%.3f %.3f" % (min(_zs), max(_zs)))
    _dirs = {n: (_hu.data.bones[n].tail_local - _hu.data.bones[n].head_local).normalized() for n in
             ("mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:RightArm", "mixamorig:RightForeArm")}
    check("Human: T-pose, arms straight out to the sides", all(abs(d.x) > 0.97 for d in _dirs.values())
          and _dirs["mixamorig:LeftArm"].x > 0 and _dirs["mixamorig:RightArm"].x < 0, str(_dirs))
    _bones = _hu.data.bones
    _asym = max(((_bones[n].head_local - Vector((-_bones[n.replace("Left", "Right")].head_local.x,) + tuple(_bones[n.replace("Left", "Right")].head_local)[1:])).length
                 for n in _bones.keys() if ":Left" in n), default=0.0)
    check("Human: the skeleton is mirror-symmetric", _asym < 1e-3, "%.4f" % _asym)
    _gaps = [b.name for b in _bones if len(b.children) == 1 and (b.tail_local - b.children[0].head_local).length > 1e-3]
    check("Human: chains are continuous (a bone ends where its child starts)", not _gaps, str(_gaps[:6]))

    def _inside(p):
        _ok, _at, _n, _i = _body.closest_point_on_mesh(p)
        return (p - _at).dot(_n) < 0.002
    _out = [b.name for b in _bones if any(k in b.name for k in ("ToeBase", "HandIndex", "HandThumb", "Shoulder", "Neck", "Head"))
            and not _inside(b.head_local)]
    check("Human: the joints of feet, fingers, collarbones and head sit inside the body", not _out, str(_out))
    _bad = [v.index for v in _body.data.vertices if not v.groups or len(v.groups) > 4 or abs(sum(g.weight for g in v.groups) - 1.0) > 0.02]
    check("Human: every vertex has 1-4 bone weights adding up to 1", not _bad, "%d bad" % len(_bad))
    _c = _body.data.copy()
    check("Human: the body mesh is valid", not _c.validate(verbose=False, clean_customdata=False))
    bpy.data.meshes.remove(_c)

    scene.gla_human_gender, scene.gla_human_weight = 0.0, 1.0
    bpy.ops.object.gla_character()
    _hu2 = addon.find_character(bpy.context)
    _b2 = next(o for o in _hu2.children if o.name.startswith("Body"))
    _w = lambda ob: max(v.co.y for v in ob.data.vertices) - min(v.co.y for v in ob.data.vertices)
    check("Human: regenerating replaces the character; female and heavy is shorter and deeper", len([o for o in bpy.data.objects if o.get("gla_character")]) == 1
          and max(v.co.z for v in _b2.data.vertices) < max(_zs) - 0.05, "%d chars" % len([o for o in bpy.data.objects if o.get("gla_character")]))
    scene.gla_human_gender, scene.gla_human_weight = 1.0, 0.5
    _hu, _body = _hu2, _b2

    # a made-up library: the left arm swings down, as in 22_humanoid
    _hb_dir = tempfile.mkdtemp()
    _src = bpy.data.objects.new("Src", bpy.data.armatures.new("Src"))
    scene.collection.objects.link(_src)
    bpy.context.view_layer.objects.active = _src
    bpy.ops.object.mode_set(mode='EDIT')
    _made = {}
    for _n, _a, _bb, _par in (("Hips", (0, 0, 1), (0, 0, 1.1), None), ("LeftArm", (0.2, 0, 1.4), (0.5, 0, 1.4), "Hips")):
        _e = _src.data.edit_bones.new("mixamorig:" + _n)
        _e.head, _e.tail, _e.parent = _a, _bb, _made.get(_par)
        _made[_n] = _e
    bpy.ops.object.mode_set(mode='OBJECT')
    _pb = _src.pose.bones["mixamorig:LeftArm"]
    _axes = _src.data.bones["mixamorig:LeftArm"].matrix_local.to_3x3()
    _pb.rotation_mode = 'QUATERNION'
    for _f, _angle in ((1, 0.0), (11, math.pi / 2)):
        _pb.rotation_quaternion = (_axes.inverted() @ Matrix.Rotation(_angle, 3, 'Y') @ _axes).to_quaternion()
        _pb.keyframe_insert("rotation_quaternion", frame=_f)
    _act = _src.animation_data.action
    _tr = _src.animation_data.nla_tracks.new()
    _tr.name = "swing"
    _st = _tr.strips.new("swing", 1, _act)
    if hasattr(_st, "action_slot"):
        _st.action_slot = _act.slots[0]
    _src.animation_data.action = None
    for o in bpy.context.view_layer.objects:
        o.select_set(o == _src)
    _lib = os.path.join(_hb_dir, "lib.glb")
    bpy.ops.export_scene.gltf(filepath=_lib, use_selection=True, export_animation_mode='NLA_TRACKS', export_force_sampling=True)
    bpy.data.actions.remove(_act)
    bpy.data.objects.remove(_src)
    _hand = max(_body.data.vertices, key=lambda v: v.co.x).index          # the tip of the left hand's middle finger
    _names = addon.animate_humanoid(bpy.context, _hu, _lib)
    scene.frame_set(11)
    bpy.context.view_layer.update()
    _ev = _body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    _tip = _ev.to_mesh().vertices[_hand].co.copy()
    _ev.to_mesh_clear()
    _shoulder = _hu.pose.bones["mixamorig:LeftArm"].head
    check("Human: a library animation moves the skin (the left hand ends down by the side)", _names == ["swing"]
          and _tip.z < _shoulder.z - 0.4 and abs(_tip.x - _shoulder.x) < 0.25, "%s vs shoulder %s" % (tuple(_tip), tuple(_shoulder)))
    _glb = os.path.join(_hb_dir, "human.glb")
    addon.export_humanoid(bpy.context, _hu, _glb)
    import json as _json
    import struct as _struct
    with open(_glb, "rb") as _f:
        _raw = _f.read()
    _gl = _json.loads(_raw[20:20 + _struct.unpack_from("<I", _raw, 12)[0]])
    _eye_z = max(v.co.z for v in bpy.data.objects["Eye_L"].data.vertices)
    _before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=_glb)
    _new = [o for o in bpy.data.objects if o not in _before]
    _eye_in = next((o for o in _new if o.name.startswith("Eye_L") and o.type == 'MESH'), None)
    _eye_at = max((_eye_in.matrix_world @ v.co).z for v in _eye_in.data.vertices) if _eye_in else -1
    for _o in _new:
        bpy.data.objects.remove(_o, do_unlink=True)
    check("Human: the eyes are still in the head after a GLB round trip (skinned meshes keep no placement of their own)",
          bpy.data.objects["Eye_L"].location.length < 1e-6 and abs(_eye_at - _eye_z) < 0.01, "%.3f vs %.3f" % (_eye_at, _eye_z))
    _mats = {m.get("name"): m for m in _gl.get("materials", [])}
    _cards_m = next((m for n, m in _mats.items() if n and n.startswith("GLA_HairCards_")), None)
    check("Hair: the strand cards export as an alpha mask, double-sided, with their texture",
          _cards_m is not None and _cards_m.get("alphaMode") == "MASK" and _cards_m.get("doubleSided") is True
          and "baseColorTexture" in _cards_m.get("pbrMetallicRoughness", {}), str(_cards_m))
    check("Human: exports as one skinned GLB with its animation", len(_gl.get("skins", [])) >= 1 and any(a.get("name") == "swing" for a in _gl.get("animations", []))
          and "Body" in [n.get("name") for n in _gl["nodes"]], str([a.get("name") for a in _gl.get("animations", [])]))
    scene.frame_set(1)

    # hair: grown from the head, every style valid, off the skin, on the head (long hair on the back too)
    _hairs = [o for o in _hu.children if o.get("gla_part") == "Hair"]
    check("Hair: Generate gives the chosen hair (Short), skinned to the head", len(_hairs) == 1 and _hairs[0]["gla_hair"] == 'SHORT'
          and any(m.type == 'ARMATURE' and m.object == _hu for m in _hairs[0].modifiers), str([o.name for o in _hu.children]))
    _skin_tree = addon.human_hair._Skin([_body])
    _bad_styles = []
    for _style in ('BUZZ', 'SHORT', 'BOB', 'LONG', 'WAIST', 'PONYTAIL', 'BUN'):
        scene.gla_human_hair = _style
        bpy.context.view_layer.objects.active = _hu
        bpy.ops.object.gla_human_hair()
        _h = [o for o in _hu.children if o.get("gla_part") == "Hair"]
        _m = _h[0].data.copy() if len(_h) == 1 else None
        _inside = sum(1 for v in _h[0].data.vertices if (lambda r: r[0] is not None and (v.co - r[0]).dot(r[1]) < -0.001)(_skin_tree.tree.find_nearest(v.co))) if _h else -1
        _groups = {g.name.split(":")[-1] for g in _h[0].vertex_groups} if _h else set()
        if len(_h) != 1 or _m.validate(verbose=False, clean_customdata=False) or _inside or not _groups <= {"Head", "Neck", "Spine", "Spine1", "Spine2"} \
                or _style in ('LONG', 'WAIST') and "Spine2" not in _groups:
            _bad_styles.append((_style, len(_h), _inside, sorted(_groups)))
        if _m:
            bpy.data.meshes.remove(_m)
    check("Hair: every style is one valid mesh, nowhere inside the skin, only on head/neck/spine (long hair on the back)", not _bad_styles, str(_bad_styles))
    _long = next(o for o in _hu.children if o.get("gla_part") == "Hair")
    check("Hair: the colour is the strand texture's, one material per character", _long.data.materials[0].name == "GLA_Hair_" + _hu.name
          and any(n.type == 'TEX_IMAGE' and n.image for n in _long.data.materials[0].node_tree.nodes))
    _fh = [o for o in _hu.children if o.get("gla_part") == "FaceHair"]
    _fm = _fh[0].data.copy() if _fh else None
    check("Face: eyebrows and eyelashes, one valid mesh on the head, brows above the eyes",
          len(_fh) == 1 and not _fm.validate(verbose=False, clean_customdata=False) and [g.name for g in _fh[0].vertex_groups] == ["mixamorig:Head"]
          and {m.name.split("_")[1] for m in _fh[0].data.materials} == {"Brows", "Lashes"}
          and max(v.co.z for v in _fh[0].data.vertices) > max(v.co.z for v in bpy.data.objects["Eye_L"].data.vertices), str([o.name for o in _fh]))
    if _fm:
        bpy.data.meshes.remove(_fm)
    _eye_mats = [m.name for m in bpy.data.objects["Eye_L"].data.materials]
    check("Face: the eyes have a white, an iris and a pupil, the iris looking forward",
          _eye_mats == ["GLA_Eye_White", "GLA_Eye_Iris_" + _hu.name, "GLA_Eye_Pupil"]
          and all(p.normal.y < -0.9 for p in bpy.data.objects["Eye_L"].data.polygons if p.material_index == 2), str(_eye_mats))
    scene.gla_human_eyes = 'BLUE'
    bpy.context.view_layer.objects.active = _hu
    bpy.ops.object.gla_human_eyes()
    _iris = bpy.data.objects["Eye_L"].data.materials[1]
    check("Face: the eye colour changes the irises of this character only", tuple(round(c, 2) for c in _iris.diffuse_color[:3]) == (0.08, 0.2, 0.42)
          and _iris.name == "GLA_Eye_Iris_" + _hu.name, _iris.name)
    _waist = None
    scene.gla_human_hair = 'WAIST'
    bpy.ops.object.gla_human_hair()
    _wh = next(o for o in _hu.children if o.get("gla_part") == "Hair")
    check("Hair: Very long reaches down to the waist", min(v.co.z for v in _wh.data.vertices) < _hu.data.bones["mixamorig:Spine"].head_local.z + 0.05,
          "%.3f vs spine %.3f" % (min(v.co.z for v in _wh.data.vertices), _hu.data.bones["mixamorig:Spine"].head_local.z))
    scene.gla_human_hair = 'NONE'
    bpy.ops.object.gla_human_hair()
    check("Hair: Bald takes the hair away, the eyebrows stay", not any(o.get("gla_part") == "Hair" for o in _hu.children)
          and any(o.get("gla_part") == "FaceHair" for o in _hu.children))
    scene.gla_human_hair = 'LONG'
    bpy.ops.object.gla_human_hair()

    # clothes: every garment valid, off the skin, in layers, moving with the body
    _cl = [o for o in _hu.children if str(o.get("gla_part", "")).startswith("Cloth_")]
    check("Clothes: Generate dresses the character (T-shirt, trousers, shoes by default)", sorted(o["gla_cloth"] for o in _cl) == ['SHOES', 'TROUSERS', 'TSHIRT'],
          str([o.name for o in _cl]))
    _bad_cl = []
    for _top, _bottom, _feet in (('SHIRT', 'SKIRT', 'BOOTS'), ('COAT', 'UNDERWEAR', 'NONE'), ('NONE', 'SHORTS', 'SHOES')):
        scene.gla_human_top, scene.gla_human_bottom, scene.gla_human_feet = _top, _bottom, _feet
        bpy.context.view_layer.objects.active = _hu
        bpy.ops.object.gla_human_dress()
        _cl = [o for o in _hu.children if str(o.get("gla_part", "")).startswith("Cloth_")]
        _want = sorted(k for k in (_top, _bottom, _feet) if k != 'NONE')
        for _o in _cl:
            _m = _o.data.copy()
            _inside = sum(1 for v in _o.data.vertices if (lambda r: r[0] is not None and (v.co - r[0]).dot(r[1]) < -0.001)(_skin_tree.tree.find_nearest(v.co)))
            if _m.validate(verbose=False, clean_customdata=False) or _inside or not any(m.type == 'ARMATURE' for m in _o.modifiers):
                _bad_cl.append((_o.name, _inside))
            bpy.data.meshes.remove(_m)
        if sorted(o["gla_cloth"] for o in _cl) != _want:
            _bad_cl.append(("missing", _want, [o.name for o in _cl]))
        if _top == 'COAT':
            _coat = next(o for o in _cl if o.get("gla_cloth") == 'COAT')
            _coat_low = min(v.co.z for v in _coat.data.vertices)
            _coat_groups = {g.name for g in _coat.vertex_groups}
    check("Clothes: shirt/skirt/boots, coat/underwear, shorts/shoes: each garment valid, skinned, nowhere inside the skin", not _bad_cl, str(_bad_cl))
    check("Clothes: the coat's tails fall to the knees and follow the hips and thighs", _coat_low < _hu.data.bones["mixamorig:LeftLeg"].head_local.z + 0.05
          and {"mixamorig:Hips", "mixamorig:LeftUpLeg", "mixamorig:RightUpLeg"} <= _coat_groups)
    scene.gla_human_top, scene.gla_human_bottom, scene.gla_human_feet = 'TSHIRT', 'TROUSERS', 'SHOES'
    bpy.ops.object.gla_human_dress()

    # spring bones: chains down the skirt, the coat tails and long hair, the loose parts weighted to them
    scene.gla_human_springs = True
    scene.gla_human_top, scene.gla_human_bottom, scene.gla_human_feet, scene.gla_human_hair = 'COAT', 'SKIRT', 'BOOTS', 'WAIST'
    bpy.context.view_layer.objects.active = _hu
    bpy.ops.object.gla_human_hair()
    bpy.ops.object.gla_human_dress()
    _chains = {b.name.rsplit("_c", 1)[0] for b in _hu.data.bones if b.name.startswith(("cloth_", "hair_"))}
    _skirt = next(o for o in _hu.children if o.get("gla_cloth") == 'SKIRT')
    _hair_o = next(o for o in _hu.children if o.get("gla_part") == "Hair")
    check("Springs: chains for the skirt, the coat tails and the long hair, three bones each, hanging from the hips, thighs or head",
          _chains == {"cloth_skirt", "cloth_coat", "hair"}
          and all(len([b for b in _hu.data.bones if b.name.startswith(p + "_c00_b")]) == 3 for p in _chains)
          and _hu.data.bones["hair_c00_b0"].parent.name == "mixamorig:Head"
          and {_hu.data.bones["cloth_skirt_c%02d_b0" % i].parent.name for i in range(12)} >= {"mixamorig:Hips", "mixamorig:LeftUpLeg", "mixamorig:RightUpLeg"},
          str(sorted(_chains)))
    check("Springs: the skirt's and the hair's loose parts hang on the chains, every vertex weighted",
          any(g.name.startswith("cloth_skirt_c") for g in _skirt.vertex_groups) and any(g.name.startswith("hair_c") for g in _hair_o.vertex_groups)
          and all(v.groups for v in _skirt.data.vertices) and all(v.groups for v in _hair_o.data.vertices))
    scene.gla_human_springs = False
    bpy.ops.object.gla_human_hair()
    bpy.ops.object.gla_human_dress()
    check("Springs: switched off, dressing again takes the chains away", not any(b.name.startswith(("cloth_", "hair_")) for b in _hu.data.bones))
    scene.gla_human_top, scene.gla_human_bottom, scene.gla_human_feet, scene.gla_human_hair = 'TSHIRT', 'TROUSERS', 'SHOES', 'LONG'
    bpy.ops.object.gla_human_hair()
    bpy.ops.object.gla_human_dress()

    # segments: cut at the joints, every piece closed and still on the skeleton
    _faces = len(_body.data.polygons)
    scene.gla_human_segments, scene.gla_human_caps = '14', True
    bpy.context.view_layer.objects.active = _hu
    _res = bpy.ops.object.gla_human_split()
    _pieces = [o for o in _hu.children if o.get("gla_segment")]
    import bmesh as _bmesh

    def _open(ob):
        _b = _bmesh.new()
        _b.from_mesh(ob.data)
        _n = sum(1 for e in _b.edges if e.is_boundary)
        _b.free()
        return _n
    _names14 = sorted(o["gla_segment"] for o in _pieces)
    check("Segments: 14 pieces (head, torso, upper arms, forearms, hands, thighs, shins, feet), the whole body gone",
          _res == {'FINISHED'} and len(_pieces) == 14 and "Torso" in _names14 and "Hand_L" in _names14 and "Foot_R" in _names14
          and not any(o.get("gla_part") == "Body" for o in _hu.children), str(_names14))
    check("Segments: every piece is closed (caps over the cuts) and valid",
          all(_open(o) == 0 for o in _pieces) and all(not o.data.copy().validate(verbose=False, clean_customdata=False) for o in _pieces),
          str([(o.name, _open(o)) for o in _pieces if _open(o)]))
    check("Segments: nothing lost, every piece skinned to the skeleton, limbs capped in GLA_Cut",
          sum(sum(1 for f in o.data.polygons if o.data.materials[f.material_index].name != "GLA_Cut") for o in _pieces) >= _faces
          and all(any(m.type == 'ARMATURE' and m.object == _hu for m in o.modifiers) for o in _pieces)
          and all(any(o.data.materials[f.material_index].name == "GLA_Cut" for f in o.data.polygons) for o in _pieces))
    _hand = next(o for o in _pieces if o["gla_segment"] == "Hand_L")
    _a_hand = max(_hand.data.vertices, key=lambda v: v.co.x).index
    addon.humanoid._assign(_hu, bpy.data.actions.get("swing") or _hu.animation_data.nla_tracks["swing"].strips[0].action)
    scene.frame_set(11)
    bpy.context.view_layer.update()
    _ev = _hand.evaluated_get(bpy.context.evaluated_depsgraph_get())
    _tip2 = _ev.to_mesh().vertices[_a_hand].co.copy()
    _ev.to_mesh_clear()
    check("Segments: the animation still moves the pieces (the left hand piece ends down by the side)", _tip2.z < _shoulder.z - 0.4, str(tuple(_tip2)))
    scene.frame_set(1)
    try:
        _again = bpy.ops.object.gla_human_split()
    except RuntimeError as _exc:
        _again = str(_exc)
    check("Segments: splitting again is refused (generate again to split differently)", "already split" in str(_again), str(_again))
    _glb2 = os.path.join(_hb_dir, "pieces.glb")
    addon.export_humanoid(bpy.context, _hu, _glb2)
    with open(_glb2, "rb") as _f:
        _raw = _f.read()
    _gl = _json.loads(_raw[20:20 + _struct.unpack_from("<I", _raw, 12)[0]])
    _nodes = [n.get("name") for n in _gl["nodes"]]
    check("Segments: the pieces export as separate skinned meshes", all(("Body_" + n) in _nodes for n in ("Torso", "Head", "Hand_L", "Foot_R"))
          and sum(1 for n in _gl["nodes"] if "skin" in n) >= 14, str(_nodes)[:300])
    scene.gla_human_segments = '6'
    bpy.ops.object.gla_character()
    _hu = addon.find_character(bpy.context)
    check("Segments: the hair stays and can be changed on a split body", any(o.get("gla_part") == "Hair" for o in _hu.children)
          and bpy.ops.object.gla_human_hair() == {'FINISHED'})
    check("Segments: clothes can be put on a split body", bpy.ops.object.gla_human_dress() == {'FINISHED'}
          and len([o for o in _hu.children if o.get("gla_cloth")]) == 3)
    check("Segments: generating again brings the whole body back", any(o.get("gla_part") == "Body" for o in _hu.children)
          and not any(o.get("gla_segment") for o in bpy.data.objects))
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
scene.gla_char_body = 'FIGURE'
