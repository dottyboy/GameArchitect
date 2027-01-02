"""Hair for the human body (human_body.py): a game-ready hair mesh grown from the body itself, no AI and no hair system.

The scalp (the head above a hairline running from the forehead down to the nape, ears left out) is lifted off the skin by
the hair's thickness; from the edge of that cap the hair falls in rows to the length the style wants on each side of the
head, kept a little off the skin so it never sinks into the neck, the shoulders or the back. A ponytail is a tapering
tube from the back of the head, a bun a ball on it. The hair is skinned to the head; long hair blends into the weights of
the skin it lies on, so it follows the back. One double-sided material with a painted strand texture.
Everything is in the character's own (armature) space: it faces -Y, up is +Z.
"""

import math
import random

import bmesh
import bpy
import numpy as np

from .human_springs import chain_weights, make_chains, remove_chains
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HAIR_ITEMS = (('NONE', "Bald", "No hair"), ('BUZZ', "Buzz cut", "Close to the scalp"), ('SHORT', "Short", "A short cut"),
              ('BOB', "Bob", "Down to the jaw at the sides and the back"), ('LONG', "Long", "Down over the shoulders and the back"),
              ('WAIST', "Very long", "Down to the waist"),
              ('PONYTAIL', "Ponytail", "Short on the head, a tail at the back"), ('BUN', "Bun", "Short on the head, a bun at the back"))
_THICK = {'BUZZ': 0.003, 'SHORT': 0.012, 'BOB': 0.014, 'LONG': 0.014, 'WAIST': 0.015, 'PONYTAIL': 0.008, 'BUN': 0.008}
HEAD = "mixamorig:Head"
_FOLLOW = ("Head", "Neck", "Spine2", "Spine1", "Spine")     # long hair follows these, never an arm


def _smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class _Skin:
    """The body's pieces as one surface to measure against, with the bone weights of every vertex."""

    def __init__(self, pieces):
        self.co, self.weights, polys = [], [], []
        for piece in pieces:
            names = {g.index: g.name for g in piece.vertex_groups}
            base = len(self.co)
            for v in piece.data.vertices:
                self.co.append(v.co.copy())
                self.weights.append({names[g.group]: g.weight for g in v.groups if g.group in names})
            polys += [[base + i for i in p.vertices] for p in piece.data.polygons]
        self.polys = polys
        self.tree = BVHTree.FromPolygons(self.co, polys)

    def outside(self, p, gap):
        """p pushed out to at least `gap` above the skin."""
        at, normal, _i, dist = self.tree.find_nearest(p)
        if at is None:
            return p
        above = (p - at).dot(normal)
        return p + normal * (gap - above) if above < gap else p

    def clear(self, p, gap, tries=4):
        """p pushed out of the skin until it is clear of every surface near it (a crease has two)."""
        for _ in range(tries):
            q = self.outside(p, gap)
            if (q - p).length < 1e-6:
                break
            p = q
        return p

    def weights_near(self, p):
        _at, _n, index, _d = self.tree.find_nearest(p)
        mix = {}
        if index is None:
            return {HEAD: 1.0}
        corners = self.polys[index]
        for i in corners:
            for name, w in self.weights[i].items():
                mix[name] = mix.get(name, 0.0) + w / len(corners)
        return mix


def cut_along(bm, value):
    """Cuts the faces of `bm` along the line where `value` (a number per vertex, interpolated along the edges) is 0, so
    a region {value >= 0} gets a smooth edge instead of the staircase of whole faces. The new vertices get interpolated
    weights and UVs. -> `value` with the new vertices (0.0) in it."""
    for v in value:
        if abs(value[v]) < 1e-5:
            value[v] = 1e-5
    cut = set()
    for edge in [e for e in bm.edges if (value[e.verts[0]] > 0) != (value[e.verts[1]] > 0)]:
        a, b = edge.verts
        _e, v = bmesh.utils.edge_split(edge, a, value[a] / (value[a] - value[b]))
        value[v] = 0.0
        cut.add(v)
    for face in list(bm.faces):
        on = [v for v in face.verts if v in cut]
        if len(on) == 2 and not any(set(e.verts) == set(on) for e in face.edges):
            bmesh.utils.face_split(face, on[0], on[1])
    return value


class _Layers(_Skin):
    """The skin and the clothes on it: a point kept out of them is out of the skin first, then out of the clothes
    (pushing off a collar alone could leave it in the neck)."""

    def __init__(self, pieces, cloths):
        super().__init__(pieces + cloths)
        self.body = _Skin(pieces)
        self.has_cloths = bool(cloths)

    def outside(self, p, gap):
        return self.clear(p, gap)

    def clear(self, p, gap, tries=4):
        for _ in range(tries):
            q = self.body.clear(p, gap)
            if self.has_cloths:
                q = _Skin.outside(self, q, gap)           # the plain one-surface push, against skin and clothes together
            if (q - p).length < 1e-6:
                break
            p = q
        return self.body.clear(p, gap)


def _strand_image(name, colour, seed=0):
    """256 x 256 streaks along V: every column a slightly different shade, with a soft highlight band."""
    rng = np.random.default_rng(seed)
    size = 256
    cols = rng.random(size)
    for _ in range(3):                                    # neighbouring strands alike, not pixel noise
        cols = (np.roll(cols, 1) + cols + np.roll(cols, -1)) / 3
    cols = (cols - cols.min()) / max(cols.max() - cols.min(), 1e-6)
    shade = 0.55 + 0.6 * cols[None, :] + 0.08 * rng.random((size, size))
    v = np.linspace(0, 1, size)[:, None]
    shade = shade + 0.25 * np.exp(-((v - 0.78) / 0.06) ** 2)   # the shine near the crown
    shown = np.clip(np.array(colour), 0, 1) ** (1 / 2.2)     # the colour picker's (linear) colour, in the image's sRGB
    rgb = np.clip(shown[None, None, :] * shade[:, :, None], 0, 1)
    pixels = np.concatenate([rgb, np.ones((size, size, 1))], axis=2).astype(np.float32)
    image = bpy.data.images.get(name) or bpy.data.images.new(name, size, size)
    if tuple(image.size) != (size, size):
        image.scale(size, size)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def _hair_material(name, colour, seed):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False                      # one layer of hair, seen from both sides
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.get("GLA Strands") or nodes.new("ShaderNodeTexImage")
    tex.name = "GLA Strands"
    tex.image = _strand_image(name + "_Strands", colour, seed)
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    mat.diffuse_color = tuple(colour) + (1.0,)
    return mat


def _boundary_loop(faces, key=len):
    """The closed loop of edges that belong to one face of `faces` scoring highest by `key` (the longest by default),
    as an ordered list of BMVerts."""
    inside = set(faces)
    edges = [e for f in faces for e in f.edges if sum(1 for g in e.link_faces if g in inside) == 1]
    nxt = {}
    for e in edges:
        a, b = e.verts
        nxt.setdefault(a, []).append(b)
        nxt.setdefault(b, []).append(a)
    seen, best = set(), []
    for start in nxt:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            options = [v for v in nxt[cur] if v is not prev and v not in seen]
            if not options:
                break
            prev, cur = cur, options[0]
            seen.add(cur)
            loop.append(cur)
        if not best or key(loop) > key(best):
            best = loop
    return best


def _drop_to(style, angle, eye, chin):
    """How far down (z) the hair falls at `angle` around the head (0 = the face, pi = the back), or None."""
    a = abs(angle)
    if style == 'BOB':
        return chin + 0.01 if a > math.radians(62) else None
    if style in ('LONG', 'WAIST'):
        if a < math.radians(75):                         # behind the ears: the face stays free
            return None
        side = _smoothstep(math.radians(75), math.radians(112), a)   # full length soon behind the ears: a U, not a V
        behind = 0.22 if style == 'LONG' else 0.5         # between the shoulder blades, or down to the waist
        middle = _smoothstep(math.radians(140), math.radians(180), a)
        return chin - 0.08 - behind * side - 0.03 * middle   # to the collarbones at the sides, rounded: longest in the middle
    return None


def add_face_hair(context, rig, colour=(0.12, 0.07, 0.04)):
    """Eyebrows and upper eyelashes from the eyes and the skin of the brow, one object "FaceHair" skinned to the head,
    in a darker shade of `colour`. -> the object, or None when the character has no eyes."""
    for child in list(rig.children):
        if child.get("gla_part") == "FaceHair":
            bpy.data.objects.remove(child, do_unlink=True)
    eyes = [c for c in rig.children if c.name.startswith("Eye_") and c.type == 'MESH']
    pieces = [c for c in rig.children if c.type == 'MESH' and str(c.get("gla_part", "")).startswith("Body")]
    if not eyes or not pieces:
        return None
    skin = _Skin(pieces)
    bm = bmesh.new()
    brow_faces, lash_faces = [], []
    brow_uv = {}
    for eye in eyes:
        xs, ys, zs = ([v.co[i] for v in eye.data.vertices] for i in range(3))
        centre = Vector(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2))
        r = (max(xs) - min(xs)) / 2
        side = 1.0 if centre.x > 0 else -1.0
        # ---- the brow: an arch above the eye laid on the skin, thick at the nose end, thin at the temple
        rows = []
        for k in range(11):
            u = k / 10
            x = centre.x + side * (-1.2 * r + u * 3.2 * r)
            z = centre.z + 1.5 * r + 0.3 * r * math.sin(math.pi * min(1.0, u * 1.15)) - 0.35 * r * u
            hit = skin.tree.ray_cast(Vector((x, centre.y - 0.2, z)), Vector((0, 1, 0)), 0.4)
            if hit[0] is None:
                continue
            at, normal = hit[0], hit[1]
            up = (Vector((0, 0, 1)) - normal * normal.z).normalized()
            half = 0.5 * r * (0.95 - 0.55 * u)
            lift = normal * 0.0012
            # a little wider than the hairs themselves: the texture's transparent margin softens the outline
            pair = (bm.verts.new(at + lift - up * half * 1.35), bm.verts.new(at + lift + up * half * 1.35))
            brow_uv[pair[0]], brow_uv[pair[1]] = (u, 0.0), (u, 1.0)
            rows.append(pair)
        for (a, b), (c, d) in zip(rows, rows[1:]):
            brow_faces.append(bm.faces.new((a, c, d, b)))
        # ---- the lashes: a fringe on the upper lid's edge, out and up, shorter towards the corners. The edge is found
        # with rays from the front: going up from the eye's centre, the last height where the eyeball is seen, not skin
        base, tips = [], []
        for k in range(13):
            dx = r * (-0.85 + 1.7 * k / 12)
            edge = None
            z = centre.z
            while z < centre.z + 1.2 * r:
                dz = z - centre.z
                inside = r * r - dx * dx - dz * dz
                hit = skin.tree.ray_cast(Vector((centre.x + dx, centre.y - 0.2, z)), Vector((0, 1, 0)), 0.4)
                if inside <= 0 or (hit[0] is not None and hit[0].y < centre.y - math.sqrt(inside)):
                    edge = hit
                    break
                z += 0.0004
            if edge is None or edge[0] is None:
                continue
            base.append(edge[0] + Vector((0, -0.0006, 0.0003)))
        for _ in range(2):                                # the edge found ray by ray is a little jagged: smooth it
            base = [base[0]] + [(base[i - 1] + base[i] * 2 + base[i + 1]) / 4 for i in range(1, len(base) - 1)] + [base[-1]] if len(base) > 2 else base
        count = len(base)
        for i, p in enumerate(base):
            k = 6 + (i - (count - 1) / 2) * 12 / max(count - 1, 1)
            length = r * 0.32 * (1.0 - 0.6 * abs(k - 6) / 6)
            tips.append(bm.verts.new(p + Vector((side * 0.15 * (k - 6) / 6, -0.8, 0.6)).normalized() * length))
        base = [bm.verts.new(p) for p in base]
        for i in range(len(base) - 1):
            lash_faces.append(bm.faces.new((base[i], base[i + 1], tips[i + 1], tips[i])))
    dark = tuple(c * 0.6 for c in colour)
    mesh = bpy.data.meshes.new("FaceHair")
    for f in lash_faces:
        f.material_index = 1
    uv = bm.loops.layers.uv.new("UVMap")
    for f in brow_faces:
        for corner in f.loops:
            corner[uv].uv = brow_uv.get(corner.vert, (0.0, 0.0))
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(_alpha_material("GLA_Brows_" + rig.name, _brow_rgba(dark), dark))
    lashes = bpy.data.materials.get("GLA_Lashes_" + rig.name) or bpy.data.materials.new("GLA_Lashes_" + rig.name)
    lashes.use_nodes = True
    lashes.use_backface_culling = False
    bsdf = lashes.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.012, 0.01, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.7
    lashes.diffuse_color = (0.015, 0.012, 0.01, 1.0)
    mesh.materials.append(lashes)
    obj = bpy.data.objects.new("FaceHair", mesh)
    obj["gla_part"] = "FaceHair"
    for collection in rig.users_collection:
        collection.objects.link(obj)
    obj.parent = rig
    obj.matrix_parent_inverse = pieces[0].matrix_parent_inverse.copy()
    obj.vertex_groups.new(name=HEAD).add(list(range(len(mesh.vertices))), 1.0, 'REPLACE')
    obj.modifiers.new("Armature", 'ARMATURE').object = rig
    return obj


def add_hair(context, rig, style='SHORT', colour=(0.12, 0.07, 0.04), seed=0):
    """Replaces the character's hair with `style` (HAIR_ITEMS), and its eyebrows and eyelashes in a darker shade of
    the same colour (those stay on a bald head too). -> the hair object, or None for NONE."""
    add_face_hair(context, rig, colour)
    for child in list(rig.children):
        if child.get("gla_part") == "Hair":
            bpy.data.objects.remove(child, do_unlink=True)
    if style == 'NONE':
        return None
    pieces = [c for c in rig.children if c.type == 'MESH' and str(c.get("gla_part", "")).startswith("Body")]
    head_piece = next((c for c in pieces if c.get("gla_part") in ("Body", "Body_Head")), None)
    if head_piece is None:
        raise ValueError("Hair needs a human body (Body: Human (MPFB))")
    cloths = [c for c in rig.children if c.type == 'MESH' and str(c.get("gla_part", "")).startswith("Cloth_")]
    skin = _Layers(pieces, cloths)                        # long hair lies on the clothes, not under them
    bones = rig.data.bones
    top = bones[HEAD].tail_local.z
    neck = bones[HEAD].head_local.z
    eyes = [c for c in rig.children if c.name.startswith("Eye_")]
    def centre_z(e):                                      # the eyes' vertices are in the character's space
        zs = [v.co.z for v in e.data.vertices]
        return (max(zs) + min(zs)) / 2
    eye = sum(centre_z(e) for e in eyes) / len(eyes) if eyes else neck + 0.48 * (top - neck)
    chin = eye - 0.52 * (eye - neck) - 0.03
    group = head_piece.vertex_groups.get(HEAD)
    hv = [v for v in head_piece.data.vertices if any(g.group == group.index and g.weight > 0.5 for g in v.groups)]
    front_y = min(v.co.y for v in hv)
    back_y = max(v.co.y for v in hv)
    half = max(abs(v.co.x) for v in hv)
    centre_y = (front_y + back_y) / 2 + 0.01
    z_front = eye + 0.72 * (top - eye)                    # the hairline on the forehead
    z_back = eye - 0.35 * (eye - neck)                    # and at the nape

    def scalp(co):
        """> 0 on the scalp: above the hairline (higher at the temples), the ears left out; piecewise linear, so the
        edge can be cut exactly where it is 0."""
        t = min(1.0, max(0.0, (co.y - front_y) / (back_y - front_y)))
        temples = 0.018 * (1.0 - t) * min(1.0, abs(co.x) / half)
        above = co.z - (z_front + (z_back - z_front) * t + temples)
        ear = max(0.8 * half - abs(co.x), co.z - (eye + 0.35 * (top - eye)), co.y - (centre_y + 0.03))
        return min(above, ear)

    thick = _THICK[style]
    bm = bmesh.new()
    src = bmesh.new()
    src.from_mesh(head_piece.data)
    deform = src.verts.layers.deform.verify()
    value = cut_along(src, {v: scalp(v.co) for v in src.verts})
    src.normal_update()
    scalp_faces = [f for f in src.faces if all(value.get(v, -1) >= 0 for v in f.verts)
                   and sum(v[deform].get(group.index, 0.0) for v in f.verts) / len(f.verts) > 0.3]
    scalp = scalp_faces
    if not scalp:
        src.free()
        raise ValueError("No scalp found on this head")
    made = {}
    for f in scalp:
        for v in f.verts:
            if v not in made:
                edge = 0.25 + 0.75 * _smoothstep(0.0, 0.03, value.get(v, 0.0))          # thin at the hairline
                lift = thick * edge * (1.0 + 0.8 * _smoothstep(z_front - 0.01, top, v.co.z))   # fuller on top
                made[v] = bm.verts.new(skin.outside(v.co + v.normal * lift, thick * 0.8))
    for f in scalp:
        bm.faces.new([made[v] for v in f.verts])
    loop = _boundary_loop(scalp)
    src.free()

    # ---- the hair falling from the edge of the cap
    rows = 10
    columns = []
    for v in loop:
        start = made[v].co
        angle = math.atan2(start.x, -(start.y - centre_y))
        end = _drop_to(style, angle, eye, chin)
        if end is None or start.z - end < 0.02:
            columns.append(None)
            continue
        out = Vector((start.x, start.y - centre_y, 0.0))
        out = out.normalized() if out.length > 1e-6 else Vector((0, 1, 0))
        if style in ('LONG', 'WAIST'):
            end += 0.05                                   # the shell stops short: the strands make the ends
        column = [made[v]]
        for k in range(1, rows + 1):
            t = k / rows
            p = Vector((start.x, start.y, start.z + (end - start.z) * t)) + out * (0.012 * t)
            if style in ('LONG', 'WAIST'):
                # long hair gathers behind the back as it falls instead of spreading over the shoulders
                p.x = start.x * (1.0 - 0.22 * _smoothstep(0.0, 0.6, t))
                p.y = max(p.y, start.y + (centre_y + 0.08 - start.y) * _smoothstep(0.0, 0.5, t) * (1 if start.y < centre_y + 0.08 else 0))
            column.append(bm.verts.new(skin.clear(p, thick)))
        columns.append(column)
    for i in range(len(loop)):
        a, b = columns[i], columns[(i + 1) % len(loop)]
        if a is None or b is None:
            continue
        for k in range(rows):
            bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
    # where no hair falls, the edge of the cap tapers down onto the skin instead of ending in a step
    edge = {}
    for i, v in enumerate(loop):
        if columns[i] is None:
            p = made[v].co
            at, normal, _idx, _d = skin.tree.find_nearest(p + Vector((0, 0, -0.008)))
            edge[i] = bm.verts.new(at + normal * 0.0015) if at is not None else None
    for i in range(len(loop)):
        j = (i + 1) % len(loop)
        if edge.get(i) is not None and edge.get(j) is not None:
            bm.faces.new((made[loop[i]], made[loop[j]], edge[j], edge[i]))

    roots = [nv.co.copy() for nv in made.values()]

    # ---- a ponytail or a bun at the back of the head
    back_at = Vector((0.0, back_y, eye + 0.25 * (top - eye)))
    tail_line = []
    fall_lines = [(c[0].co.copy(), c[-1].co.copy()) for c in columns if c is not None]
    if style == 'PONYTAIL':
        tail_line = _tail(bm, skin, back_at, top - neck)
    elif style == 'BUN':
        _bun(bm, skin, Vector((0.0, back_y, eye + 0.55 * (top - eye))), 0.045 * (top - neck) / 0.2)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        coords = []
        for corner in face.loops:
            p = corner.vert.co
            coords.append([(math.atan2(p.x, -(p.y - centre_y)) + math.pi) / (2 * math.pi) * 4, (top - p.z) * 3])
        us = [c[0] for c in coords]
        if max(us) - min(us) > 2:                          # across the seam at the back
            for c in coords:
                if c[0] < 2:
                    c[0] += 4
        for corner, c in zip(face.loops, coords):
            corner[uv].uv = c
    if style != 'BUZZ':
        gather = {'PONYTAIL': back_at, 'BUN': Vector((0.0, back_y, eye + 0.55 * (top - eye)))}.get(style)
        crown = Vector((0.0, centre_y + 0.3 * (back_y - centre_y), top))
        _cards(bm, uv, skin, style, thick, roots, crown, gather, centre_y, eye, chin, seed)
    mesh = bpy.data.meshes.new("Hair")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(_hair_material("GLA_Hair_" + rig.name, tuple(c * 0.55 for c in colour), seed))   # the shadow under the strands
    mesh.materials.append(_card_material("GLA_HairCards_" + rig.name, colour, seed))
    obj = bpy.data.objects.new("Hair", mesh)
    obj["gla_part"] = "Hair"
    obj["gla_hair"] = style
    obj["gla_hair_colour"] = list(colour)
    obj["gla_hair_seed"] = seed
    for collection in rig.users_collection:
        collection.objects.link(obj)
    obj.parent = rig
    obj.matrix_parent_inverse = head_piece.matrix_parent_inverse.copy()

    # ---- weights: the head, and below the neck the skin the hair lies on
    groups = {}
    for v in mesh.vertices:
        blend = _smoothstep(neck + 0.02, neck - 0.12, v.co.z)
        mix = {HEAD: 1.0 - blend}
        if blend > 0:
            near = {n: w for n, w in skin.weights_near(v.co).items() if n.split(":")[-1] in _FOLLOW} or {"mixamorig:Spine2": 1.0}
            total_near = sum(near.values())
            for name, w in near.items():
                mix[name] = mix.get(name, 0.0) + blend * w / total_near
        top4 = sorted(mix.items(), key=lambda kv: -kv[1])[:4]
        total = sum(w for _n, w in top4) or 1.0
        for name, w in top4:
            if w / total > 0.01:
                if name not in groups:
                    groups[name] = obj.vertex_groups.new(name=name)
                groups[name].add([v.index], w / total, 'REPLACE')
    remove_chains(context, rig, "hair")
    if rig.get("gla_springs") and (style in ('LONG', 'WAIST') and len(fall_lines) >= 4 or style == 'PONYTAIL' and tail_line):
        _hair_chains(context, rig, obj, style, fall_lines, tail_line, centre_y, neck, groups)
    obj.modifiers.new("Armature", 'ARMATURE').object = rig
    context.view_layer.update()
    return obj


def _hair_chains(context, rig, obj, style, fall_lines, tail_line, centre_y, neck, groups):
    """Spring-bone chains from the head down the long hair (or the ponytail), and the hanging part weighted to them."""
    if style == 'PONYTAIL':
        lines = [(tail_line[1], tail_line[-1])]
    else:
        count = 8 if style == 'LONG' else 10
        behind = sorted(fall_lines, key=lambda ln: math.atan2(ln[0].x, -(ln[0].y - centre_y)) % (2 * math.pi))
        lines = [behind[round(i * (len(behind) - 1) / (count - 1))] for i in range(count)]
    chains = make_chains(context, rig, "hair", lines, HEAD, (0.0, centre_y))
    top_z = max(ln[0].z for ln in lines)
    for v in obj.data.vertices:
        if style == 'PONYTAIL':
            along = lines[0][1] - lines[0][0]
            t = (v.co - lines[0][0]).dot(along) / along.length_squared
            dist = (v.co - (lines[0][0] + along * max(0.0, min(1.0, t)))).length
            blend = 1.0 if (t > 0.0 and dist < 0.06) else 0.0
        else:
            blend = _smoothstep(min(top_z, neck + 0.02), neck - 0.06, v.co.z)
        if blend <= 0.0:
            continue
        old = {obj.vertex_groups[g.group].name: g.weight for g in v.groups}
        mix = {n: w * (1.0 - blend) for n, w in old.items()}
        for name, w in chain_weights(v.co, chains, (0.0, centre_y)).items():
            mix[name] = mix.get(name, 0.0) + w * blend
        for index in [g.group for g in v.groups]:
            obj.vertex_groups[index].remove([v.index])
        top4 = sorted(mix.items(), key=lambda kv: -kv[1])[:4]
        total = sum(w for _n, w in top4) or 1.0
        for name, w in top4:
            if w / total > 0.01:
                if name not in groups:
                    groups[name] = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
                groups[name].add([v.index], w / total, 'REPLACE')


def _strands_rgba(colour, seed, size=512):
    """Loose strands on a transparent background: wavy, each a little different in shade, darker at the root (top),
    ending at different lengths with soft tips. -> float32 RGBA pixels, bottom row first (Blender's order)."""
    rng = np.random.default_rng(seed + 11)
    shown = np.clip(np.array(colour), 0, 1) ** (1 / 2.2)
    rgb = np.zeros((size, size, 3), np.float32)
    alpha = np.zeros((size, size), np.float32)
    v = np.linspace(0.0, 1.0, size)                       # 0 = root (top of the image), 1 = tip
    cols = np.arange(size)
    for _ in range(170):
        x0 = rng.uniform(0, size)
        wave = rng.uniform(2, 7) * np.sin(v * rng.uniform(4, 10) + rng.uniform(0, 6.3)) + rng.uniform(-14, 14) * v
        centre = (x0 + wave) % size
        end = rng.uniform(0.55, 1.0)
        width = rng.uniform(0.8, 2.0)
        fade = np.clip((end - v) / 0.18, 0, 1)            # a soft tip
        dist = np.abs(cols[None, :] - centre[:, None])
        dist = np.minimum(dist, size - dist)
        a = np.clip(width - dist, 0, 1) * fade[:, None]
        tint = shown * rng.uniform(0.7, 1.25) * (0.65 + 0.35 * v)[:, None]
        better = a > alpha
        alpha = np.where(better, a, alpha)
        rgb = np.where(better[:, :, None], tint[:, None, :], rgb)
    rgba = np.concatenate([np.clip(rgb, 0, 1), alpha[:, :, None]], axis=2)
    return rgba[::-1].astype(np.float32)                  # Blender stores the bottom row first


def _brow_rgba(colour, seed=3, width=256, height=64):
    """Short hairs along a brow (u: from the nose outwards, v: bottom to top): upright and dense at the inner end,
    lying along the brow and thinning out towards the temple, the band narrowing outwards. -> RGBA rows, bottom first."""
    rng = np.random.default_rng(seed)
    shown = np.clip(np.array(colour), 0, 1) ** (1 / 2.2)
    rgb = np.zeros((height, width, 3), np.float32)
    alpha = np.zeros((height, width), np.float32)
    ys, xs = np.mgrid[0:height, 0:width]
    for _ in range(260):
        u = rng.random() ** 1.3                           # more hairs at the inner end
        half = 0.38 - 0.2 * u                             # the band's half height, in v
        v = 0.5 + rng.uniform(-half, half) * 0.8
        angle = math.radians(75 - 95 * min(1.0, u * 1.4) + rng.uniform(-12, 12))
        length = rng.uniform(9, 18)
        x0, y0 = u * (width - 1), v * (height - 1)
        dx, dy = math.cos(angle) * length, math.sin(angle) * length
        # distance of every pixel from the segment
        t = np.clip(((xs - x0) * dx + (ys - y0) * dy) / (dx * dx + dy * dy), 0, 1)
        dist = np.hypot(xs - (x0 + t * dx), ys - (y0 + t * dy))
        a = np.clip(1.1 - dist, 0, 1) * (1.0 - 0.5 * t)    # thinner towards the tip
        better = a > alpha
        alpha = np.where(better, a, alpha)
        rgb = np.where(better[:, :, None], (shown * rng.uniform(0.75, 1.2))[None, None, :], rgb)
    return np.concatenate([np.clip(rgb, 0, 1), alpha[:, :, None]], axis=2).astype(np.float32)


def _alpha_material(name, rgba, colour):
    """A material from an RGBA texture, cut out by its alpha (exported to glTF as an alpha mask), seen from both sides."""
    height, width = rgba.shape[:2]
    image = bpy.data.images.get(name + "_Tex") or bpy.data.images.new(name + "_Tex", width, height, alpha=True)
    if tuple(image.size) != (width, height):
        image.scale(width, height)
    image.pixels.foreach_set(rgba.ravel())
    image.alpha_mode = 'STRAIGHT'
    image.pack()
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    for attr, value in (("blend_method", 'CLIP'), ("surface_render_method", 'DITHERED')):
        try:
            setattr(mat, attr, value)
        except (AttributeError, TypeError):
            pass
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    tex = tree.nodes.get("GLA Strands") or tree.nodes.new("ShaderNodeTexImage")
    tex.name = "GLA Strands"
    tex.image = image
    cut = tree.nodes.get("GLA Cutoff") or tree.nodes.new("ShaderNodeMath")
    cut.name = "GLA Cutoff"
    cut.operation = 'GREATER_THAN'                         # the glTF exporter reads this as alphaMode MASK
    cut.inputs[1].default_value = 0.35
    tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    tree.links.new(tex.outputs["Alpha"], cut.inputs[0])
    tree.links.new(cut.outputs[0], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.5
    mat.diffuse_color = tuple(colour) + (1.0,)
    return mat


def _card_material(name, colour, seed):
    """The strands' texture, cut out by its alpha, seen from both sides."""
    return _alpha_material(name, _strands_rgba(colour, seed, 512), colour)


def _cards(bm, uv, skin, style, thick, roots, crown, gather, centre_y, eye, chin, seed):
    """Strips of strands over the cap, each from a root on the scalp along the way the hair grows: away from the crown
    and lying on the head for short hair, then falling for a bob or long hair, towards the tie for a ponytail or a bun,
    short at the front so the face stays free. Material 1, UVs over a random part of the strands texture."""
    rng = random.Random(seed * 7 + len(roots))
    count = {'SHORT': 110, 'BOB': 150, 'LONG': 170, 'WAIST': 190, 'PONYTAIL': 110, 'BUN': 110}.get(style, 100)
    picks = rng.sample(roots, min(count, len(roots)))
    down = Vector((0, 0, -1))
    shell = BVHTree.FromBMesh(bm)                         # the cap (and its falling hair): the shape the strands lie on

    def outward(p, n):
        ref = p - Vector((0.0, centre_y, min(p.z, eye)))
        return n if n.dot(ref) >= 0 else -n

    def on_shell(p, lift):
        at, n, _i, _d = shell.find_nearest(p)
        if at is None:
            return p, Vector((0, 0, 1))
        n = outward(p, n)
        return at + n * lift, n

    for k, root in enumerate(picks):
        lift = 0.0015 + 0.004 * (k / len(picks))          # later cards lie a little higher: layers
        start, normal = on_shell(root, lift)
        aim = (gather - start) if gather is not None else (start - crown)
        if style in ('LONG', 'WAIST', 'BOB') and gather is None and start.z < crown.z - 0.03:
            aim = aim + Vector((0.0, 0.12, 0.0))          # long hair at the sides goes back behind the ears, not over the face
        flow = aim - normal * aim.dot(normal)
        if flow.length < 1e-4:
            flow = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0))
        flow.normalize()
        angle = math.atan2(start.x, -(start.y - centre_y))
        falls = _drop_to(style, angle, eye, chin)
        if gather is not None:
            length = max(0.02, (gather - start).length * 0.95)
        elif falls is not None:
            length = (start.z - falls) + rng.uniform(-0.03, 0.07)   # uneven ends, most below the shell
        else:
            length = rng.uniform(0.045, 0.07)
        if abs(angle) < math.radians(60) and gather is None:
            length = min(length, rng.uniform(0.035, 0.055))   # the fringe stays above the brows
        steps = max(3, min(16, int(length / 0.018)))
        step = length / steps
        width = rng.uniform(0.018, 0.028) * (1.25 if falls is not None else 1.0)
        points, normals, p, d = [start], [normal], start, flow
        for i in range(steps):
            hang = 0.15 if falls is None and gather is None else 0.5
            d = d + down * hang * (i + 1) / steps
            if style in ('LONG', 'WAIST') and p.z < chin:
                d = d + Vector((-p.x * 0.5, 0.3, 0.0))            # off the shoulders and a little together, onto the back
            d = (d - normals[-1] * d.dot(normals[-1])).normalized()     # along the surface
            want = p + d * step
            at, _n, _i, _d = shell.find_nearest(want)
            if falls is not None and want.z < chin and at is not None and (want - at).length > lift + 0.012 and want.z < at.z:
                nxt, n = skin.clear(want, thick), normals[-1]     # below the end of the shell: hanging free
            else:
                nxt, n = on_shell(want, lift)
            if (nxt - p).length > 1e-6:
                d = (nxt - p).normalized()
            points.append(nxt)
            normals.append(n)
            p = nxt
        u0 = rng.uniform(0.0, 0.55)
        prev = None
        for i, q in enumerate(points):
            n = normals[i]
            tangent = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)])
            across = n.cross(tangent).normalized() if tangent.length > 1e-6 else Vector((1, 0, 0))
            half = width * 0.5 * (1.0 - 0.45 * i / (len(points) - 1))
            pair = (bm.verts.new(skin.clear(q - across * half, 0.002)), bm.verts.new(skin.clear(q + across * half, 0.002)))
            if prev is not None:
                face = bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
                face.material_index = 1
                v0, v1 = (i - 1) / (len(points) - 1), i / (len(points) - 1)
                for corner, (uu, vv) in zip(face.loops, ((u0, 1 - v0), (u0 + 0.45, 1 - v0), (u0 + 0.45, 1 - v1), (u0, 1 - v1))):
                    corner[uv].uv = (uu, vv)
            prev = pair


def _ring(bm, centre, axis, radius, sides=8):
    side = axis.orthogonal().normalized()
    up = axis.cross(side).normalized()
    return [bm.verts.new(centre + (side * math.cos(2 * math.pi * k / sides) + up * math.sin(2 * math.pi * k / sides)) * radius)
            for k in range(sides)]


def _tail(bm, skin, start, head_size):
    """A tapering tube from the back of the head, first out and then down, off the skin."""
    rings, prev, centres = [], None, []
    length = 1.4 * head_size
    for k in range(11):
        t = k / 10
        centre = start + Vector((0, 0.035 + 0.02 * math.sin(t * math.pi / 2), -length * t * t * 0.9 - 0.02 * t))
        radius = 0.028 * (1.0 - 0.6 * t) * head_size / 0.2
        centre = skin.outside(centre, radius + 0.006)
        axis = (centre - prev).normalized() if prev is not None else Vector((0, 0.3, -1)).normalized()
        rings.append(_ring(bm, centre, axis, radius))
        centres.append(centre.copy())
        prev = centre
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            bm.faces.new((a[i], a[(i + 1) % len(a)], b[(i + 1) % len(b)], b[i]))
    tip = bm.verts.new(prev + (prev - rings[-2][0].co).normalized() * 0.0 + Vector((0, 0, -0.02)))
    last = rings[-1]
    for i in range(len(last)):
        bm.faces.new((last[i], last[(i + 1) % len(last)], tip))
    return centres


def _bun(bm, skin, at, radius):
    centre = skin.outside(at, radius * 0.75)
    made = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=radius)
    for v in made["verts"]:
        v.co = skin.outside(v.co * Vector((1.0, 0.8, 0.85)) + centre, 0.002)
